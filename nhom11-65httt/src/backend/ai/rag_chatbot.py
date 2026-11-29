
import json
import os
import re
import unicodedata
import urllib.request
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .data_repository import DataRepository


def safe_json(value):
    if isinstance(value, dict):
        return value
    try:
        result = json.loads(value) if isinstance(value, str) else {}
        return result if isinstance(result, dict) else {}
    except (ValueError, TypeError):
        return {}


def _safe_json_list(value):
    if isinstance(value, list):
        return value
    try:
        result = json.loads(value) if isinstance(value, str) else []
        return result if isinstance(result, list) else []
    except (ValueError, TypeError):
        return []


def _strip_accents(text):
    normalized = unicodedata.normalize("NFD", str(text or ""))
    return "".join(ch for ch in normalized if unicodedata.category(ch) != "Mn").replace("đ", "d").replace("Đ", "D").lower()


def _to_dataframe(filtered_df):
    if filtered_df is None:
        return pd.DataFrame()
    if isinstance(filtered_df, pd.DataFrame):
        return filtered_df.copy()
    return DataRepository.from_records(list(filtered_df)).load_listings()


def _has_known_fee(fees_value):
    fees = safe_json(fees_value)
    return any(
        isinstance(entry, dict) and entry.get("status") in {"known", "free", "included"}
        for entry in fees.values()
    )


def listing_text(row):
    amenities = safe_json(row.get("amenities_json") or row.get("amenities") or "{}")

    known_amenities = [
        key for key, value in amenities.items()
        if value is True
    ]

    return " ".join([
        str(row.get("title", "")),
        str(row.get("description_clean", "")),
        str(row.get("district", "")),
        str(row.get("ward", "")),
        str(row.get("room_type", "")),
        str(row.get("source_name", "")),
        " ".join(known_amenities),
    ])


def calculate_kpis(df):
    """Tính KPI trực tiếp từ tập dữ liệu đang phân tích."""

    if df is None or df.empty:
        return {
            "sample_size": 0,
            "average_rent": None,
            "median_rent": None,
            "min_rent": None,
            "max_rent": None,
            "average_area": None,
            "median_area": None,
            "district_counts": {},
            "district_medians": {},
            "room_type_counts": {},
            "affordability": {
                "under_2m_count": 0, "under_2m_pct": 0.0,
                "under_3m_count": 0, "under_3m_pct": 0.0,
                "under_4m_count": 0, "under_4m_pct": 0.0,
                "under_5m_count": 0, "under_5m_pct": 0.0,
                "by_district_under_3m": {},
            },
            "source_quality": {},
        }

    prices = pd.to_numeric(
        df["rent_vnd_month"], errors="coerce"
    )
    areas = pd.to_numeric(
        df["area_m2"], errors="coerce"
    )

    valid_price = prices[prices > 0]
    valid_area = areas[areas > 0]
    total_valid_price = int(len(valid_price))

    district_medians = {}
    district_under_3m = {}
    if "district" in df.columns:
        for dist, group in df.groupby("district", dropna=False):
            g_prices = pd.to_numeric(group["rent_vnd_month"], errors="coerce")
            g_valid = g_prices[g_prices > 0]
            if len(g_valid):
                district_medians[str(dist)] = round(float(g_valid.median()), 0)
                u3 = int((g_valid <= 3_000_000).sum())
                district_under_3m[str(dist)] = {
                    "count": u3,
                    "total": int(len(g_valid)),
                    "pct": round(u3 / len(g_valid) * 100, 1),
                }

    def _under(limit):
        if not total_valid_price:
            return 0, 0.0
        cnt = int((valid_price <= limit).sum())
        return cnt, round(cnt / total_valid_price * 100, 1)

    u2c, u2p = _under(2_000_000)
    u3c, u3p = _under(3_000_000)
    u4c, u4p = _under(4_000_000)
    u5c, u5p = _under(5_000_000)

    source_quality = {}
    if "source_name" in df.columns:
        for src, group in df.groupby("source_name", dropna=False):
            flags_col = group["quality_flags_json"] if "quality_flags_json" in group.columns else pd.Series([[]] * len(group))
            dup_cnt = int(sum("POSSIBLE_DUPLICATE" in _safe_json_list(v) for v in flags_col))
            posted_col = group["posted_date"] if "posted_date" in group.columns else pd.Series([""] * len(group))
            missing_posted = int(sum(pd.isna(v) or not str(v).strip() for v in posted_col))
            fees_col = group["fees_json"] if "fees_json" in group.columns else group.get("fees", pd.Series([{}] * len(group)))
            missing_fees = int(sum(not _has_known_fee(v) for v in fees_col))
            source_quality[str(src)] = {
                "count": int(len(group)),
                "missing_posted_date": missing_posted,
                "possible_duplicate": dup_cnt,
                "missing_fees": missing_fees,
            }

    return {
        "sample_size": int(len(df)),
        "average_rent": round(float(valid_price.mean()), 0)
            if len(valid_price) else None,
        "median_rent": round(float(valid_price.median()), 0)
            if len(valid_price) else None,
        "min_rent": round(float(valid_price.min()), 0)
            if len(valid_price) else None,
        "max_rent": round(float(valid_price.max()), 0)
            if len(valid_price) else None,
        "average_area": round(float(valid_area.mean()), 2)
            if len(valid_area) else None,
        "median_area": round(float(valid_area.median()), 2)
            if len(valid_area) else None,
        "district_counts": {
            str(key): int(value)
            for key, value in df["district"].value_counts().items()
        } if "district" in df.columns else {},
        "district_medians": district_medians,
        "room_type_counts": {
            str(key): int(value)
            for key, value in df["room_type"].value_counts().items()
        } if "room_type" in df.columns else {},
        "affordability": {
            "under_2m_count": u2c, "under_2m_pct": u2p,
            "under_3m_count": u3c, "under_3m_pct": u3p,
            "under_4m_count": u4c, "under_4m_pct": u4p,
            "under_5m_count": u5c, "under_5m_pct": u5p,
            "by_district_under_3m": district_under_3m,
        },
        "source_quality": source_quality,
    }


def _filter_df_for_query(question, df):
    """Lọc lát cắt dữ liệu tương ứng với quận, loại phòng, mức giá, nguồn trong câu hỏi."""
    if df is None or df.empty:
        return df, {}

    q_norm = _strip_accents(question)
    slice_df = df.copy()
    filters = {}

    # 1. Quận (hỗ trợ hỏi 1 hoặc nhiều quận cùng lúc)
    district_aliases = {
        "Đống Đa": ["dong da"],
        "Thanh Xuân": ["thanh xuan"],
        "Cầu Giấy": ["cau giay"],
    }
    matched_districts = [
        dist for dist, keys in district_aliases.items()
        if any(k in q_norm for k in keys)
    ]
    if matched_districts and "district" in slice_df.columns:
        slice_df = slice_df[slice_df["district"].isin(matched_districts)]
        filters["districts"] = matched_districts

    # 2. Loại phòng
    room_aliases = {
        "studio_mini": ["studio"],
        "loft_room": ["gac xep", "gac lung", "co gac"],
        "self_contained": ["khep kin"],
        "shared_place": ["o ghep", "giuong tang"],
        "room": ["phong tro", "phong don"],
    }
    matched_types = [
        rtype for rtype, keys in room_aliases.items()
        if any(k in q_norm for k in keys)
    ]
    # Tránh lọc 'phong tro' chung chung nếu user chỉ hỏi thị trường phòng trọ tổng quát hoặc nhắc cả studio
    specific_types = [t for t in matched_types if t != "room"]
    if specific_types and "room_type" in slice_df.columns:
        slice_df = slice_df[slice_df["room_type"].isin(specific_types)]
        filters["room_types"] = specific_types

    # 3. Ngưỡng giá (ví dụ "dưới 3 triệu", "duoi 3.5 tr")
    price_match = re.search(r"(?:duoi|<=|toi da|khong qua)\s*(\d+(?:[.,]\d+)?)\s*(?:tr|trieu|m)\b", q_norm)
    if price_match and "rent_vnd_month" in slice_df.columns:
        max_rent = float(price_match.group(1).replace(",", ".")) * 1_000_000
        slice_df = slice_df[pd.to_numeric(slice_df["rent_vnd_month"], errors="coerce") <= max_rent]
        filters["max_rent_vnd"] = int(max_rent)

    # 4. Nguồn thu thập
    source_aliases = {
        "muaban": ["muaban", "mua ban"],
        "phongtro123": ["phongtro123", "phong tro 123"],
        "mixstay": ["mixstay"],
    }
    matched_sources = [
        src for src, keys in source_aliases.items()
        if any(k in q_norm for k in keys)
    ]
    if matched_sources and "source_name" in slice_df.columns:
        slice_df = slice_df[slice_df["source_name"].isin(matched_sources)]
        filters["sources"] = matched_sources

    return slice_df, filters


def retrieve_listings(question, df, top_k=6):
    """Truy xuất tin liên quan bằng TF-IDF và cosine similarity."""

    if df is None or df.empty:
        return []

    search_df = df.reset_index(drop=True)
    corpus = search_df.apply(listing_text, axis=1).tolist()
    if not any(text.strip() for text in corpus):
        return []

    try:
        vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            max_features=10000,
        )
        matrix = vectorizer.fit_transform(corpus)
        query_vector = vectorizer.transform([question or ""])
        scores = cosine_similarity(query_vector, matrix).flatten()
    except ValueError:
        return []

    top_indices = scores.argsort()[::-1][:top_k]

    results = []
    for index in top_indices:
        if scores[index] <= 0:
            continue

        row = search_df.iloc[index]
        area_val = pd.to_numeric(row.get("area_m2"), errors="coerce")
        rent_val = pd.to_numeric(row.get("rent_vnd_month"), errors="coerce")

        results.append({
            "listing_id": str(row.get("listing_id", "")),
            "title": str(row.get("title", "")),
            "district": str(row.get("district", "")),
            "ward": "" if pd.isna(row.get("ward")) else str(row.get("ward", "")),
            "room_type": str(row.get("room_type", "")),
            "source_name": str(row.get("source_name", "")),
            "area_m2": float(area_val) if pd.notna(area_val) else None,
            "rent_vnd_month": float(rent_val) if pd.notna(rent_val) else None,
            "similarity": round(float(scores[index]), 4),
        })

    # Nếu truy vấn quá tổng quát (similarity=0 hết), vẫn trả mẫu đại diện đầu tiên của lát cắt
    if not results and len(search_df) > 0:
        for _, row in search_df.head(min(top_k, len(search_df))).iterrows():
            area_val = pd.to_numeric(row.get("area_m2"), errors="coerce")
            rent_val = pd.to_numeric(row.get("rent_vnd_month"), errors="coerce")
            results.append({
                "listing_id": str(row.get("listing_id", "")),
                "title": str(row.get("title", "")),
                "district": str(row.get("district", "")),
                "ward": "" if pd.isna(row.get("ward")) else str(row.get("ward", "")),
                "room_type": str(row.get("room_type", "")),
                "source_name": str(row.get("source_name", "")),
                "area_m2": float(area_val) if pd.notna(area_val) else None,
                "rent_vnd_month": float(rent_val) if pd.notna(rent_val) else None,
                "similarity": 0.0,
            })

    return results


def _call_gemini_rest(key, model_name, prompt):
    """Fallback gọi Gemini REST API bằng thư viện chuẩn khi chưa cài google-genai."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10.0) as resp:
        if resp.status == 200:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts and parts[0].get("text"):
                    return parts[0]["text"], None
    return None, "empty_response"


def generate_with_gemini(prompt, api_key=None):
    """Gọi Gemini (SDK hoặc REST fallback); trả None nếu không khả dụng."""

    key = api_key or os.getenv("GEMINI_API_KEY")

    if not key:
        return None, "missing_api_key"

    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    try:
        from google import genai

        client = genai.Client(api_key=key)
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
        )

        if not response or not response.text:
            return None, "empty_response"

        return response.text, None

    except ImportError:
        try:
            return _call_gemini_rest(key, model_name, prompt)
        except Exception as exc:
            return None, type(exc).__name__
    except Exception as exc:
        return None, type(exc).__name__


def _build_rag_fallback_answer(question, kpis, slice_kpis, applied_filters, listings):
    """Sinh câu trả lời fallback chính xác dựa trên số liệu thực của lát cắt & toàn tập."""
    active_kpi = slice_kpis if applied_filters and slice_kpis["sample_size"] > 0 else kpis
    n = active_kpi["sample_size"]
    if n == 0:
        return (
            f"Không tìm thấy tin đăng nào phù hợp với điều kiện lọc trong dữ liệu hiện hành "
            f"(tổng tập dữ liệu gốc: n = {kpis['sample_size']} tin)."
        )

    med = active_kpi.get("median_rent")
    avg = active_kpi.get("average_rent")
    min_r = active_kpi.get("min_rent")
    max_r = active_kpi.get("max_rent")
    med_area = active_kpi.get("median_area")
    aff = active_kpi.get("affordability", {})

    lines = [
        f"**Kết quả truy xuất dữ liệu thật (Cỡ mẫu đối chiếu: n = {n} tin"
        + (f", điều kiện lọc: `{applied_filters}`" if applied_filters else "")
        + "):**"
    ]
    if med is not None:
        lines.append(
            f"- **Giá thuê trung vị:** `{med:,.0f} đ/tháng` | **Trung bình:** `{avg:,.0f} đ/tháng` "
            f"| **Biên độ:** `{min_r:,.0f} – {max_r:,.0f} đ`"
        )
    if med_area is not None:
        lines.append(f"- **Diện tích trung vị:** `{med_area:.1f} m²`")
    if active_kpi.get("district_medians"):
        dist_parts = [
            f"{d}: `{v:,.0f} đ` ({active_kpi['district_counts'].get(d, 0)} tin)"
            for d, v in active_kpi["district_medians"].items()
        ]
        lines.append("- **Mặt bằng theo quận:** " + " | ".join(dist_parts))
    if aff:
        lines.append(
            f"- **Độ phủ ngân sách sinh viên (≤ 3 triệu):** `{aff.get('under_3m_count', 0)}/{n}` tin "
            f"(`{aff.get('under_3m_pct', 0)}%`)."
        )
    if applied_filters.get("sources") and active_kpi.get("source_quality"):
        src_parts = [
            f"`{src}`: {meta['count']} tin (thiếu ngày đăng: {meta['missing_posted_date']}, nghi trùng: {meta['possible_duplicate']}, thiếu phí: {meta['missing_fees']})"
            for src, meta in active_kpi["source_quality"].items()
        ]
        lines.append("- **Chất lượng nguồn tin:** " + "; ".join(src_parts))
    if listings:
        ids = ", ".join(f"`{item['listing_id']}`" for item in listings[:4])
        lines.append(f"- **Mã tin dẫn chứng tiêu biểu:** {ids}")

    return "\n".join(lines)


def ask_rag_assistant(question, api_key=None, repository=None, filtered_df=None):
    """Hỏi đáp thị trường dựa trên dữ liệu sạch TV1 hoặc lát cắt UI."""

    if filtered_df is not None:
        df = _to_dataframe(filtered_df)
    else:
        repository = repository or DataRepository()
        df = repository.load_listings()

    # Tách mặc định tập theo phòng khi tính thống kê giá phòng, trừ khi tập đã lọc chỉ toàn 'person'
    if not df.empty and "price_basis" in df.columns:
        room_df = df[df["price_basis"].astype(str).str.strip().str.lower() == "room"].copy()
        analysis_df = room_df if not room_df.empty else df.copy()
    else:
        analysis_df = df

    kpis = calculate_kpis(analysis_df)
    slice_df, applied_filters = _filter_df_for_query(question, analysis_df)
    slice_kpis = calculate_kpis(slice_df) if applied_filters else kpis

    retrieval_pool = slice_df if (applied_filters and not slice_df.empty) else analysis_df
    listings = retrieve_listings(question, retrieval_pool, top_k=6)

    context = {
        "overall_kpis": kpis,
        "applied_query_filters": applied_filters,
        "slice_kpis": slice_kpis,
        "retrieved_listings": listings,
    }

    prompt = f"""
Bạn là trợ lý phân tích thị trường phòng trọ.

Chỉ sử dụng thông tin trong dữ liệu JSON được cung cấp.
Không tự tạo số liệu, địa điểm, tiện ích hoặc tin đăng.
Nếu dữ liệu không đủ để trả lời, hãy nói rõ giới hạn.
Phân biệt giá trung bình, giá trung vị và số lượng tin.
Khi nêu ví dụ tin đăng, phải ghi đúng listing_id.
Không được xem tin có giá thấp hơn dự đoán là chắc chắn rẻ tốt.
Không suy luận xu hướng tăng giảm theo thời gian từ dữ liệu này.

Câu hỏi:
{question}

Dữ liệu:
{json.dumps(context, ensure_ascii=False, default=str)}

Hãy trả lời bằng tiếng Việt, ngắn gọn, có số liệu và nêu
cỡ mẫu khi sử dụng thống kê.
"""

    answer, error = generate_with_gemini(prompt, api_key)

    if answer:
        return {
            "status": "success",
            "answer": answer,
            "sample_size": slice_kpis["sample_size"] if applied_filters else kpis["sample_size"],
            "kpis": slice_kpis if applied_filters and slice_kpis["sample_size"] > 0 else kpis,
            "overall_kpis": kpis,
            "applied_filters": applied_filters,
            "sources": listings,
            "provider": "Gemini",
        }

    return {
        "status": "fallback",
        "answer": _build_rag_fallback_answer(question, kpis, slice_kpis, applied_filters, listings),
        "sample_size": slice_kpis["sample_size"] if applied_filters else kpis["sample_size"],
        "kpis": slice_kpis if applied_filters and slice_kpis["sample_size"] > 0 else kpis,
        "overall_kpis": kpis,
        "applied_filters": applied_filters,
        "sources": listings,
        "provider": "local_tfidf",
        "fallback_reason": error,
    }


def summarize_slice(filtered_df, kpi_dict=None, api_key=None):
    """Sinh tóm tắt điều hành 3-5 nhận định."""

    df = _to_dataframe(filtered_df)
    if df.empty:
        return {
            "status": "empty",
            "summary": ["Không có dữ liệu phù hợp để lập báo cáo."],
            "sample_size": 0,
            "provider": "local_statistics",
        }

    computed_kpis = kpi_dict if kpi_dict is not None else calculate_kpis(df)

    prompt = f"""
Bạn là chuyên gia phân tích thị trường phòng trọ.

Hãy viết 3-5 gạch đầu dòng nhận định thị trường bằng tiếng Việt.
Chỉ sử dụng số liệu trong KPI được cung cấp.
Không tự tạo dữ liệu hoặc khẳng định quan hệ nhân quả.
Nếu mẫu nhỏ hoặc thiếu dữ liệu, phải nêu hạn chế.

KPI:
{json.dumps(computed_kpis, ensure_ascii=False, default=str)}

Số bản ghi trong tập dữ liệu: {len(df)}
"""

    answer, error = generate_with_gemini(prompt, api_key)

    if answer:
        return {
            "status": "success",
            "summary": answer,
            "sample_size": int(len(df)),
            "provider": "Gemini",
        }

    med_rent = computed_kpis.get("median_rent")
    med_area = computed_kpis.get("median_area")
    aff = computed_kpis.get("affordability", {})
    u3c = aff.get("under_3m_count", 0)
    u3p = aff.get("under_3m_pct", 0.0)

    summary = [
        f"Tập dữ liệu đang phân tích gồm **{len(df)}** tin đăng.",
        (
            f"Giá thuê trung vị đạt **{med_rent:,.0f} VNĐ/tháng** "
            f"(trung bình **{computed_kpis.get('average_rent', 0):,.0f} VNĐ/tháng**)."
        ) if med_rent is not None else "Không đủ dữ liệu giá thuê.",
        (
            f"Diện tích trung vị đạt **{med_area:.1f} m²**; tỷ lệ tin có giá ≤ 3 triệu/tháng là **{u3p}%** ({u3c}/{len(df)} tin)."
        ) if med_area is not None else f"Tỷ lệ tin có giá ≤ 3 triệu/tháng là **{u3p}%** ({u3c}/{len(df)} tin).",
        "Nhận định chỉ phản ánh lát cắt dữ liệu thu thập được và cần đối chiếu thực tế tiền cọc/phí điện nước.",
    ]

    return {
        "status": "fallback",
        "summary": summary,
        "sample_size": int(len(df)),
        "provider": "local_statistics",
        "fallback_reason": error,
    }

