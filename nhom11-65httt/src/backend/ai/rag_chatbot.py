
import json
import os
import re
import logging
import socket
import unicodedata
import urllib.request
from urllib.error import HTTPError, URLError
import pandas as pd


from .data_repository import DataRepository
from .corpus_index import retrieve_crawl
from .chat_policy import CHAT_SYSTEM_PROMPT, failure_reply, route_question

logger = logging.getLogger(__name__)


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
            "valid_price_count": 0,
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
            "quality_counts": {},
        }

    prices = pd.to_numeric(
        df["rent_vnd_month"], errors="coerce"
    )
    areas = pd.to_numeric(
        df["area_m2"], errors="coerce"
    )

    valid_price = prices[(prices > 0) & (prices < float("inf"))]
    valid_area = areas[(areas > 0) & (areas < float("inf"))]
    total_valid_price = int(len(valid_price))

    district_medians = {}
    district_under_3m = {}
    if "district" in df.columns:
        for dist, group in df.groupby("district", dropna=False):
            g_prices = pd.to_numeric(group["rent_vnd_month"], errors="coerce")
            g_valid = g_prices[(g_prices > 0) & (g_prices < float("inf"))]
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
        "valid_price_count": total_valid_price,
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
        "quality_counts": {
            "missing_deposit_count": int((
                pd.to_numeric(df.get("deposit_vnd", pd.Series(index=df.index, dtype=float)), errors="coerce").isna()
                & pd.to_numeric(df.get("deposit_months", pd.Series(index=df.index, dtype=float)), errors="coerce").isna()
            ).sum()) if {"deposit_vnd", "deposit_months"} & set(df.columns) else None,
            "imprecise_location_count": int((
                ~df["geo_confidence"].isin(["confirmed", "approximate"])
                | pd.to_numeric(df["latitude"], errors="coerce").isna()
                | pd.to_numeric(df["longitude"], errors="coerce").isna()
            ).sum()) if {"geo_confidence", "latitude", "longitude"} <= set(df.columns) else None,
        },
    }


def _filter_df_for_query(question, df, inherited_filters=None):
    """Lọc lát cắt dữ liệu tương ứng với quận, loại phòng, mức giá, nguồn trong câu hỏi."""
    q_norm = _strip_accents(question)
    slice_df = df.copy()
    filters = dict(inherited_filters or {})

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
    if matched_districts:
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
    if specific_types:
        filters["room_types"] = specific_types

    # 3. Ngưỡng giá (ví dụ "dưới 3 triệu", "duoi 3.5 tr")
    price_match = re.search(r"(?:duoi|<=|toi da|khong qua|ngan sach)\s*(\d+(?:[.,]\d+)?)\s*(?:tr|trieu|m)\b", q_norm)
    if price_match and "rent_vnd_month" in slice_df.columns:
        max_rent = float(price_match.group(1).replace(",", ".")) * 1_000_000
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
    if matched_sources:
        filters["sources"] = matched_sources

    if "khong gioi han ngan sach" in q_norm or "bo gioi han gia" in q_norm:
        filters.pop("max_rent_vnd", None)
    if "tat ca loai phong" in q_norm:
        filters.pop("room_types", None)
    if "tat ca cac quan" in q_norm:
        filters.pop("districts", None)
    for key, column in (("districts", "district"), ("room_types", "room_type"), ("sources", "source_name")):
        if filters.get(key) and column in slice_df:
            slice_df = slice_df[slice_df[column].isin(filters[key])]
    if "max_rent_vnd" in filters and "rent_vnd_month" in slice_df:
        prices = pd.to_numeric(slice_df["rent_vnd_month"], errors="coerce")
        slice_df = slice_df[(prices > 0) & (prices <= filters["max_rent_vnd"])]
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
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity
        vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            max_features=10000,
        )
        matrix = vectorizer.fit_transform(corpus)
        query_vector = vectorizer.transform([question or ""])
        scores = cosine_similarity(query_vector, matrix).flatten()
    except ImportError:
        tokens = set(_strip_accents(question).split())
        scores = pd.Series([len(tokens.intersection(_strip_accents(text).split())) for text in corpus]).to_numpy()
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


def _call_gemini_rest(key, model_name, prompt, system_instruction=None):
    """One bounded request; keys stay in headers and failures use stable codes."""
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": .2, "maxOutputTokens": 2048},
    }
    if system_instruction:
        payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=12.0) as response:
        data = json.loads(response.read().decode("utf-8"))
    candidates = data.get("candidates") or []
    if not candidates:
        return None, "blocked_response" if data.get("promptFeedback", {}).get("blockReason") else "empty_response"
    candidate = candidates[0]
    reason = candidate.get("finishReason")
    if reason != "STOP":
        return None, "empty_response" if reason in ("MAX_TOKENS", None) else "blocked_response"
    answer = "".join(part.get("text", "") for part in candidate.get("content", {}).get("parts", [])
                     if not part.get("thought")).strip()
    return (answer, None) if answer and len(answer) <= 6000 else (None, "empty_response")


def generate_with_gemini(prompt, api_key=None, system_instruction=None, model_name=None):
    """No SDK retries: service outages must not hold the chat UI indefinitely."""
    key = (os.getenv("GEMINI_API_KEY", "") if api_key is None else api_key).strip()
    if not key:
        return None, "missing_api_key"
    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", model_name):
        return None, "model_unavailable"
    try:
        return _call_gemini_rest(key, model_name, prompt, system_instruction)
    except HTTPError as exc:
        return None, {400: "invalid_request", 401: "invalid_api_key", 403: "permission_denied",
                      404: "model_unavailable", 429: "rate_limited"}.get(exc.code, "service_unavailable")
    except (TimeoutError, socket.timeout):
        return None, "timeout"
    except URLError as exc:
        return None, "timeout" if isinstance(exc.reason, (TimeoutError, socket.timeout)) else "network_error"
    except OSError:
        return None, "network_error"
    except (ValueError, KeyError, TypeError, AttributeError):
        return None, "empty_response"


def _build_rag_fallback_answer(question, kpis, slice_kpis, applied_filters, listings):
    """Answer only the requested measurable statistic, without unrelated references."""
    q = _strip_accents(question)
    n = slice_kpis.get("sample_size", 0)
    if not n:
        return failure_reply("no_matches")
    label = ", ".join(applied_filters.get("districts") or []) or "phạm vi đang hỏi"
    valid = slice_kpis.get("valid_price_count", 0)
    unit = "đồng/người/tháng" if slice_kpis.get("price_basis") == "person" else "đồng/phòng/tháng"
    aff = slice_kpis.get("affordability", {})
    if any(term in q for term in ("thieu phi", "thong tin phi", "thieu ngay dang")):
        field = "missing_posted_date" if "ngay dang" in q else "missing_fees"
        count = sum(meta[field] for meta in slice_kpis.get("source_quality", {}).values())
        return f"Có {count}/{n} tin thiếu {'ngày đăng' if field == 'missing_posted_date' else 'thông tin phí'} trong phạm vi đang hỏi."
    quality = slice_kpis.get("quality_counts", {})
    requested_quality = []
    for term, field, quality_label in (("tien coc", "missing_deposit_count", "thiếu thông tin tiền cọc"),
                               ("toa do", "imprecise_location_count", "chưa xác định được tọa độ đủ chính xác")):
        if term in q:
            if quality.get(field) is None:
                return None
            count = quality[field]
            requested_quality.append(f"{count}/{n} tin {quality_label} ({count/n*100:.1f}%)")
    if requested_quality:
        return "Trong phạm vi đang hỏi: " + "; ".join(requested_quality) + "."
    if any(term in q for term in ("wifi", "ban cong", "dieu hoa", "an toan", "uy tin")):
        return None
    if any(term in q for term in ("ty le", "phan tram", "do phu", "dap ung")) and slice_kpis.get("requested_budget"):
        budget = slice_kpis["requested_budget"]
        if not budget["denominator"]:
            return "Chưa có giá hợp lệ để tính tỷ lệ đáp ứng ngân sách. Bạn có thể đổi phạm vi dữ liệu."
        return f"Có {budget['count']}/{budget['denominator']} tin có giá hợp lệ đáp ứng mức ≤ {budget['limit_vnd']:,.0f} {unit} ({budget['percent']}%) tại {label}."
    if applied_filters.get("max_rent_vnd") or any(term in q for term in ("so tin", "bao nhieu tin", "so luong", "bao nhieu phong")):
        return f"Có {n} tin đăng khớp điều kiện trong dữ liệu. Số tin không tương đương số phòng còn trống."
    medians = slice_kpis.get("district_medians", {})
    if any(term in q for term in ("chenh", "so sanh")) and len(medians) >= 2:
        names = [d for d in applied_filters.get("districts", list(medians)) if d in medians][:2]
        a, b = names
        basis_text = "người" if slice_kpis.get("price_basis") == "person" else "phòng"
        return (f"Giá thuê trung vị tại {a} là {medians[a]:,.0f} {unit}, tại {b} là {medians[b]:,.0f} {unit}; "
                f"chênh {abs(medians[a]-medians[b]):,.0f} đồng. Phạm vi đối chiếu gồm {n} tin thuê theo {basis_text}.")
    if "dien tich" in q:
        area = slice_kpis.get("median_area")
        return f"Diện tích trung vị tại {label} là {area:g} m² (phạm vi {n} tin)." if area is not None else "Chưa có diện tích hợp lệ để tính chỉ số này."
    if any(term in q for term in ("gia", "trung vi", "trung binh")):
        field, name = ("average_rent", "trung bình") if "trung binh" in q else ("median_rent", "trung vị")
        if "thap nhat" in q:
            field, name = "min_rent", "thấp nhất"
        elif "cao nhat" in q:
            field, name = "max_rent", "cao nhất"
        value = slice_kpis.get(field)
        if value is None:
            return "Chưa có giá thuê hợp lệ để tính chỉ số này. Bạn có thể đổi khu vực hoặc nguồn dữ liệu."
        return f"Giá chào thuê {name} tại {label} là {value:,.0f} {unit}, tính trên {valid} tin có giá hợp lệ."
    return None


def _retrieved_reference_lines(listings):
    if not listings:
        return ["Không tìm thấy bản ghi tham khảo có nội dung trùng với câu hỏi trong chỉ mục dữ liệu cào."]
    lines = ["**Tin liên quan trong toàn bộ dữ liệu cào (có thể là tin cũ, trùng hoặc đã bị loại):**"]
    for item in listings[:3]:
        title = str(item.get("title") or "Không có tiêu đề").strip()
        status = item.get("record_status") or "không rõ trạng thái"
        lines.append(f"- `{item['listing_id']}` · {title} · trạng thái: `{status}`.")
    return lines


def _conversation_context(question, history):
    """Bound prompt history and inherit structured scope only for follow-up questions."""
    messages = [m for m in (history or []) if m.get("role") in ("user", "assistant")][-12:]
    prompt_history = [{"role": m["role"], "content": str(m.get("content", ""))[:4000]} for m in messages]
    previous = next((m.get("context") or {} for m in reversed(messages) if m["role"] == "assistant" and m.get("context")), {})
    q = _strip_accents(question)
    followup = bool(re.search(r"^(con\b|the\b|vay\b|neu\b)|\b(quan do|o do|phong do|nhung tin do|giai thich them|noi ro hon|tai sao|bo gioi han|khong gioi han|tat ca loai phong|tat ca cac quan)\b", q))
    _, explicit_filters = _filter_df_for_query(question, pd.DataFrame(columns=["rent_vnd_month"]))
    reset_scope = any(term in q for term in ("toan thi truong", "toan bo du lieu", "cau hoi moi"))
    followup = (followup or bool(previous and not explicit_filters)) and not reset_scope
    inherited = previous.get("applied_filters", {}) if followup else {}
    intent = "statistics"
    for name, terms in {
        "features": ("yeu to", "anh huong", "tac dong", "dac trung"),
        "clusters": ("phan khuc", "phan cum", "k-means", "kmeans"),
        "anomalies": ("bat thuong", "gia hoi", "dinh gia cao"),
        "model": ("mo hinh", "sai so", "mae", "rmse", "r2", "du bao"),
    }.items():
        if any(term in q for term in terms):
            intent = name
            break
    if intent == "statistics" and followup:
        intent = previous.get("intent", "statistics")
    return prompt_history, inherited, intent


def _ai_fallback_answer(analysis, intent):
    """Explain measured model outputs when a generative service is unavailable."""
    if analysis.get("status") not in ("ready", "precomputed"):
        return "Chưa có kết quả mô hình AI cho tập tin đang hỏi. " + analysis.get("reason", "Cần đủ mẫu hợp lệ và thư viện AI.")
    price = analysis.get("price_model", {})
    lines = [f"**Phân tích AI trên {price.get('dataset_size', 0)} tin có giá và diện tích hợp lệ trong phạm vi câu hỏi.**"]
    if analysis.get("status") == "precomputed":
        lines.append("Sử dụng báo cáo đã tính sẵn cho bộ dữ liệu này.")
    if intent == "features":
        for item in price.get("feature_importance", [])[:5]:
            lines.append(f"- {item.get('label', item['feature'])}: sai số MAE tăng {item['importance']:,.0f} đồng khi hoán vị đặc trưng.")
        lines.append("Độ quan trọng phản ánh khả năng dự báo của mô hình trên mẫu kiểm thử, chưa xác lập quan hệ nhân quả.")
    elif intent == "clusters":
        cluster = analysis.get("clustering", {})
        lines.append(f"K-Means chọn {cluster.get('selected_k')} cụm, Silhouette {cluster.get('selected_silhouette')}.")
        for segment in cluster.get("segments", []):
            lines.append(f"- {segment['segment_name']}: {segment['listing_count']} tin, trung vị {segment['median_rent']:,.0f} đồng/tháng.")
    elif intent == "anomalies":
        anomalies = analysis.get("anomalies", {})
        lines.append(f"Có {anomalies.get('bargain_count', 0)} tin thấp và {anomalies.get('overpriced_count', 0)} tin cao bất thường so với dự báo ngoài mẫu.")
        for row in anomalies.get("examples", []):
            lines.append(f"- Mã tin `{row['listing_id']}` · giá chào {row.get('actual_rent', 0):,.0f} đồng.")
        lines.append("Cần kiểm tra chất lượng tin và phí phụ trội trước khi đánh giá giá thuê.")
    else:
        rf = price.get("random_forest", {})
        baseline = price.get("baseline", {})
        lines.append(f"Random Forest có MAE {rf.get('MAE', 0):,.0f} đồng, RMSE {rf.get('RMSE', 0):,.0f} đồng, R² {rf.get('R2')}.")
        lines.append(f"Baseline trung vị có MAE {baseline.get('MAE', 0):,.0f} đồng.")
    return "\n".join(lines)


def _chat_result(**overrides):
    empty = calculate_kpis(pd.DataFrame())
    result = {
        "sample_size": 0, "kpis": empty, "overall_kpis": empty, "applied_filters": {},
        "intent": "statistics", "sources": [], "ai_analysis": {}, "indexed_count": 0,
        "retrieval_method": "unavailable",
    }
    result.update(overrides)
    return result


def _safe_crawl(question, scoped_records=None):
    try:
        if scoped_records is not None:
            df = _to_dataframe(scoped_records)
            requested_id = re.search(r"\b[a-z][\w-]*:[\w-]+\b", question, re.IGNORECASE)
            if requested_id:
                matches = df[df["listing_id"].str.lower() == requested_id.group(0).lower()]
                found = matches.to_dict("records")
            else:
                found = retrieve_listings(question, df)
            return {"results": found, "indexed_count": len(df), "retrieval_method": "selected collection batch"}
        result = retrieve_crawl(question, top_k=6)
        if not isinstance(result, dict) or not isinstance(result.get("results"), list):
            raise ValueError("Invalid retrieval response")
        return result
    except Exception as exc:
        logger.warning("chat retrieval unavailable: %s", type(exc).__name__)
        return {"results": [], "indexed_count": 0, "retrieval_method": "unavailable", "status": "unavailable"}


def ask_rag_assistant(question, api_key=None, repository=None, filtered_df=None,
                      history=None, analysis_provider=None, ui_context=None, model_name=None):
    """Return concise, grounded answers; infrastructure failures never become invented statistics."""
    is_demo = (ui_context or {}).get("data_origin") == "synthetic"
    is_scoped = is_demo or bool((ui_context or {}).get("batch_id"))
    route = route_question(question, history)
    if route:
        answer = ("Xin chào! Bạn có thể hỏi về giá thuê, số tin hoặc chất lượng dữ liệu phòng trọ tại Cầu Giấy, Đống Đa và Thanh Xuân."
                  if route == "greeting" else failure_reply(route))
        if is_demo and route == "insufficient_history":
            answer = "Đang dùng dữ liệu mô phỏng. Bạn có thể xem so sánh các kỳ ở phần nhận định; số liệu đó không thể dùng để dự báo thị trường thực."
        return _chat_result(status="success" if route == "greeting" else "unsupported",
                            provider="local_policy", answer=answer, fallback_reason=route)
    question = question.strip()
    requested_id = re.search(r"\b[a-z][\w-]*:[\w-]+\b", question, re.IGNORECASE)
    if requested_id:
        requested_id = requested_id.group(0)
        crawl = _safe_crawl(question, filtered_df if is_scoped else None)
        result = _chat_result(intent="listing", indexed_count=crawl["indexed_count"], retrieval_method=crawl["retrieval_method"])
        if crawl.get("status") == "unavailable":
            return dict(result, status="unavailable", provider="local_policy", answer=failure_reply("retrieval_unavailable"), fallback_reason="retrieval_unavailable")
        listing = next((item for item in crawl["results"] if item.get("listing_id", "").lower() == requested_id.lower()), None)
        if listing is None:
            return dict(result, status="empty", provider="local_corpus", answer=failure_reply("unknown_listing"), fallback_reason="unknown_listing")
        price = pd.to_numeric(listing.get("rent_vnd_month"), errors="coerce")
        price_text = f"{price:,.0f} đồng/tháng" if pd.notna(price) and 0 < price < float("inf") else "chưa rõ giá"
        answer = (f"Tin \x60{requested_id}\x60 tại {listing.get('district') or 'khu vực chưa rõ'} có giá đăng {price_text}. "
                  f"Trạng thái dữ liệu: {listing.get('record_status') or 'chưa rõ'}; xem chi tiết và liên kết gốc trong phần dẫn chứng.")
        return dict(result, status="success", provider="local_corpus", answer=answer, sources=[listing])
    try:
        df = (_to_dataframe(filtered_df) if filtered_df is not None else
              repository.load_listings() if repository is not None else DataRepository().load_listings())
        if df.empty:
            return _chat_result(status="empty", provider="local_statistics", answer=failure_reply("no_matches"), fallback_reason="no_matches")
        if not {"rent_vnd_month", "area_m2", "price_basis"} <= set(df.columns):
            raise ValueError("Missing statistics columns")
        basis = "person" if "theo nguoi" in _strip_accents(question) else "room"
        df = df[df["price_basis"].astype(str).str.lower() == basis].copy()
        prompt_history, inherited, intent = _conversation_context(question, history)
        slice_df, filters = _filter_df_for_query(question, df, inherited)
        kpis = calculate_kpis(slice_df)
        kpis["price_basis"] = basis
        # Budget coverage questions need the denominator BEFORE the price cutoff.
        if any(term in _strip_accents(question) for term in ("ty le", "phan tram", "do phu", "dap ung")) and filters.get("max_rent_vnd"):
            threshold = filters["max_rent_vnd"]
            filters.pop("max_rent_vnd")
            slice_df, filters = _filter_df_for_query("", df, filters)
            kpis = calculate_kpis(slice_df)
            prices = pd.to_numeric(slice_df["rent_vnd_month"], errors="coerce")
            prices = prices[(prices > 0) & (prices < float("inf"))]
            count = int((prices <= threshold).sum())
            kpis["requested_budget"] = {"limit_vnd": threshold, "count": count, "denominator": len(prices),
                                       "percent": round(count/len(prices)*100, 1) if len(prices) else None}
            kpis["price_basis"] = basis
        result = _chat_result(sample_size=kpis["sample_size"], kpis=kpis, overall_kpis=calculate_kpis(df),
                              applied_filters=filters, intent=intent)
    except (OSError, ValueError, TypeError, KeyError, pd.errors.ParserError) as exc:
        logger.warning("chat data unavailable: %s", type(exc).__name__)
        return _chat_result(status="unavailable", provider="local_policy", answer=failure_reply("data_unavailable"), fallback_reason="data_unavailable")
    if slice_df.empty:
        return dict(result, status="empty", provider="local_statistics", answer=failure_reply("no_matches"), fallback_reason="no_matches")
    crawl = _safe_crawl(question, slice_df if is_scoped else None)
    result.update(sources=crawl["results"], indexed_count=crawl["indexed_count"], retrieval_method=crawl["retrieval_method"])
    analysis = {}
    if intent != "statistics":
        try:
            analysis = analysis_provider(slice_df.to_dict("records")) if analysis_provider else {"status": "unavailable"}
        except Exception as exc:
            logger.warning("chat analysis unavailable: %s", type(exc).__name__)
            analysis = {"status": "unavailable"}
        if (not isinstance(analysis, dict) or analysis.get("status") not in {"ready", "precomputed"}
                or not analysis.get("price_model")):
            return dict(result, status="unavailable", provider="local_policy", answer=failure_reply("analysis_unavailable"), fallback_reason="analysis_unavailable")
        sufficient = {
            "features": bool(analysis["price_model"].get("feature_importance")),
            "clusters": bool(analysis.get("clustering", {}).get("segments")),
            "anomalies": {"bargain_count", "overpriced_count"} <= set(analysis.get("anomalies", {})),
            "model": {"MAE", "RMSE", "R2"} <= set(analysis["price_model"].get("random_forest", {})),
        }
        if not sufficient.get(intent):
            return dict(result, status="unavailable", provider="local_policy", answer=failure_reply("analysis_unavailable"), fallback_reason="analysis_unavailable")
    result["ai_analysis"] = analysis
    context = {"applied_query_filters": filters, "slice_kpis": kpis, "retrieved_listings": crawl["results"],
               "ai_analysis": analysis, "retrieval_status": crawl.get("status", "ready"), "ui_context": ui_context or {}}
    prompt = json.dumps({"history": prompt_history, "question": question, "current_data": context}, ensure_ascii=False, default=str)
    answer, error = generate_with_gemini(prompt, api_key, system_instruction=CHAT_SYSTEM_PROMPT, model_name=model_name)
    if answer:
        return dict(result, status="success", provider="Gemini", answer=answer)
    fallback = (_ai_fallback_answer(analysis, intent) if intent != "statistics" else
                _build_rag_fallback_answer(question, kpis, kpis, filters, crawl["results"]))
    if fallback:
        notice = {
            "missing_api_key": "Tôi đang trả lời từ số liệu cục bộ.",
            "timeout": "Dịch vụ AI đang phản hồi chậm.",
            "rate_limited": "Dịch vụ AI đang giới hạn lượt hỏi.",
        }.get(error, "Kết nối AI chưa sẵn sàng; tôi dùng số liệu có sẵn.")
        if is_demo:
            notice = "Trong kịch bản mô phỏng:"
        return dict(result, status="fallback", provider="local_statistics", answer=f"{notice} {fallback}", fallback_reason=error)
    return dict(result, status="unavailable", provider="local_policy", answer=failure_reply(error), fallback_reason=error)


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

    demo_notice = "Đây là dữ liệu MÔ PHỎNG; phải ghi rõ trong từng nhận định, không coi là thị trường thực." if "data_origin" in df and (df["data_origin"] == "synthetic").all() else ""
    prompt = f"""
Bạn là chuyên gia phân tích thị trường phòng trọ.
{demo_notice}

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
        f"Tập dữ liệu {'MÔ PHỎNG ' if demo_notice else ''}đang phân tích gồm **{len(df)}** tin đăng.",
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

