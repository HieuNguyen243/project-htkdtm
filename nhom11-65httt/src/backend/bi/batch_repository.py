"""Published-batch PostgreSQL reads for the portal. No CSV or cross-batch fallback."""
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal
import re
import unicodedata
from zoneinfo import ZoneInfo

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .database_config import load_database_config

LOCAL_TZ = ZoneInfo("Asia/Bangkok")
VIETNAMESE = "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
PLAIN = "a"*17 + "e"*11 + "i"*5 + "o"*17 + "u"*11 + "y"*5 + "d"


class DatabaseError(RuntimeError):
    pass


class DatabaseUnavailable(DatabaseError):
    pass


class BatchUnavailable(DatabaseError):
    pass


def normalize_value(value):
    if isinstance(value, datetime):
        return value.astimezone(LOCAL_TZ).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def batch_metadata(row):
    batch = {k:normalize_value(v) for k,v in row.items()}
    batch.update(id=row["batch_id"], sequence=row["batch_no"], status="ready",
                 raw_count=row["raw_in_scope_count"], listing_count=row["listing_count"])
    batch["publication_window"] = ({"from":batch["publication_from"], "through":batch["publication_through"]}
                                   if row["publication_from"] and row["publication_through"] else None)
    batch["coverage_note"] = batch.get("coverage_note") or ""
    batch["cache_token"] = ":".join(str(batch.get(k) or "") for k in
                                    ("batch_id","dataset_version","checksum","raw_checksum","published_at"))
    return batch


class DatabaseBatchRepository:
    def __init__(self, connection_factory=None):
        self._factory = connection_factory or self._connect

    @staticmethod
    def _connect():
        try:
            config = load_database_config()
        except (RuntimeError,ValueError):
            raise DatabaseUnavailable("Cấu hình kết nối cơ sở dữ liệu chưa đầy đủ hoặc không hợp lệ.") from None
        return psycopg.connect(**config)

    @contextmanager
    def _cursor(self):
        try:
            with self._factory() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
                    cur.execute("SET LOCAL statement_timeout = '15000ms'")
                    yield cur
        except (psycopg.Error, OSError, RuntimeError) as exc:
            if isinstance(exc, DatabaseError):
                raise
            raise DatabaseUnavailable("Không kết nối được cơ sở dữ liệu. Vui lòng thử lại.") from None

    @staticmethod
    def _validate_id(batch_id):
        if not isinstance(batch_id,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}",batch_id):
            raise BatchUnavailable("Mã đợt không hợp lệ.")

    @classmethod
    def _batch(cls, cur, batch_id):
        cls._validate_id(batch_id)
        cur.execute("""SELECT b.*, (SELECT COUNT(*) FROM analytics.vw_listing_by_batch l
            WHERE l.batch_id=b.batch_id) AS listing_count
            FROM analytics.vw_available_batches b WHERE b.batch_id=%s""",(batch_id,))
        row = cur.fetchone()
        if row is None:
            raise BatchUnavailable("Đợt này chưa được công bố hoặc không còn được phép truy cập.")
        return batch_metadata(row)

    def list_available_batches(self):
        with self._cursor() as cur:
            cur.execute("""SELECT b.*, (SELECT COUNT(*) FROM analytics.vw_listing_by_batch l
                WHERE l.batch_id=b.batch_id) AS listing_count
                FROM analytics.vw_available_batches b ORDER BY b.batch_no DESC""")
            return [batch_metadata(row) for row in cur.fetchall()]

    def get_batch(self,batch_id):
        with self._cursor() as cur:
            return self._batch(cur,batch_id)

    def get_batch_audit(self,batch_id):
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            cur.execute("""SELECT * FROM analytics.vw_import_batch_quality
                WHERE batch_id=%s AND data_origin='real'""",(batch_id,))
            row=cur.fetchone()
            if row is None:
                raise BatchUnavailable("Chưa có nhật ký nhập của đợt đã công bố.")
            return {k:normalize_value(v) for k,v in row.items()}

    @staticmethod
    def _where(batch_id,filters=None,*,raw=False):
        filters = filters or {}
        allowed = {"sources":"source_name","districts":"district","room_types":"room_type","price_bases":"price_basis"}
        if raw:
            allowed = {"sources":"source_name","districts":"district"}
        if set(filters)-set(allowed)-({"query"} if raw else set()):
            raise ValueError("Bộ lọc không được hỗ trợ.")
        terms,params = [sql.SQL("batch_id=%s AND data_origin='real'")],[batch_id]
        for key,column in allowed.items():
            values = filters.get(key) or []
            if not isinstance(values,(list,tuple)) or len(values)>200 or not all(isinstance(v,str) for v in values):
                raise ValueError("Giá trị bộ lọc không hợp lệ.")
            if values:
                terms.append(sql.SQL("{}=ANY(%s)").format(sql.Identifier(column)))
                params.append(list(values))
        query = filters.get("query") or ""
        if not isinstance(query,str) or len(query)>300:
            raise ValueError("Từ khóa tìm kiếm không hợp lệ.")
        normalized = "".join(c for c in unicodedata.normalize("NFD",query.lower().replace("đ","d"))
                             if unicodedata.category(c)!="Mn")
        for word in normalized.split():
            terms.append(sql.SQL("translate(lower((SELECT string_agg(value,' ') FROM jsonb_each_text(raw_data))),%s,%s) LIKE %s"))
            word = word.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")
            params.extend([VIETNAMESE,PLAIN,"%"+word+"%"])
        return sql.SQL(" AND ").join(terms),params

    def get_listings(self,batch_id,filters=None):
        with self._cursor() as cur:
            metadata = self._batch(cur,batch_id)
            where,params = self._where(batch_id,filters)
            cur.execute(sql.SQL("SELECT * FROM analytics.vw_listing_by_batch WHERE {} ORDER BY listing_id").format(where),params)
            rows = [{k:normalize_value(v) for k,v in row.items()} for row in cur.fetchall()]
            if not filters and len(rows)!=metadata["listing_count"]:
                raise DatabaseError("Dữ liệu đợt thay đổi trong lúc truy vấn. Vui lòng tải lại.")
            return rows

    def get_raw_options(self,batch_id,sources=None):
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            cur.execute("""SELECT DISTINCT source_name FROM analytics.vw_raw_observation
                WHERE batch_id=%s AND data_origin='real' ORDER BY source_name""",(batch_id,))
            options = [r["source_name"] for r in cur.fetchall()]
            where,params = self._where(batch_id,{"sources":sources or []},raw=True)
            cur.execute(sql.SQL("SELECT DISTINCT district FROM analytics.vw_raw_observation WHERE {} ORDER BY district").format(where),params)
            districts = [r["district"] for r in cur.fetchall() if r["district"]]
            cur.execute("""SELECT DISTINCT jsonb_object_keys(raw_data) AS field
                FROM analytics.vw_raw_observation WHERE batch_id=%s AND data_origin='real' ORDER BY field""",(batch_id,))
            return {"sources":options,"districts":districts,"columns":[r["field"] for r in cur.fetchall()]}

    def get_raw_summary(self,batch_id,filters=None):
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            where,params = self._where(batch_id,filters,raw=True)
            cur.execute(sql.SQL("""SELECT COUNT(*) AS count,COUNT(DISTINCT source_name) AS sources,
                COUNT(DISTINCT district) AS districts FROM analytics.vw_raw_observation WHERE {}""").format(where),params)
            return cur.fetchone()

    def count_raw(self,batch_id,filters=None):
        return self.get_raw_summary(batch_id,filters)["count"]

    def get_raw_page(self,batch_id,filters=None,cursor=None,*,limit=25,page=1):
        if not isinstance(limit,int) or not 1<=limit<=500 or not isinstance(page,int) or page<1:
            raise ValueError("Phân trang không hợp lệ.")
        if cursor is not None and (not isinstance(cursor,int) or cursor<0):
            raise ValueError("Con trỏ phân trang không hợp lệ.")
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            where,params = self._where(batch_id,filters,raw=True)
            if cursor is not None:
                where = sql.SQL("{} AND observation_id>%s").format(where)
                params.append(cursor)
            params.extend([limit+1,0 if cursor is not None else (page-1)*limit])
            cur.execute(sql.SQL("SELECT * FROM analytics.vw_raw_observation WHERE {} ORDER BY observation_id LIMIT %s OFFSET %s").format(where),params)
            rows = cur.fetchall()
            return {"rows":rows[:limit],"next_cursor":rows[limit-1]["observation_id"] if len(rows)>limit else None}

    def get_raw_detail(self,batch_id,observation_id):
        if not isinstance(observation_id,int) or observation_id<=0:
            raise ValueError("Mã quan sát không hợp lệ.")
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            cur.execute("""SELECT * FROM analytics.vw_raw_observation WHERE batch_id=%s
                AND data_origin='real' AND observation_id=%s""",(batch_id,observation_id))
            row = cur.fetchone()
            if row is None:
                raise BatchUnavailable("Không tìm thấy quan sát trong đợt đang chọn.")
            return row

    def export_raw(self,batch_id,filters=None):
        """An explicit export returns all matching rows, independently of the UI page."""
        with self._cursor() as cur:
            self._batch(cur,batch_id)
            where,params = self._where(batch_id,filters,raw=True)
            cur.execute(sql.SQL("SELECT * FROM analytics.vw_raw_observation WHERE {} ORDER BY observation_id").format(where),params)
            return cur.fetchall()
