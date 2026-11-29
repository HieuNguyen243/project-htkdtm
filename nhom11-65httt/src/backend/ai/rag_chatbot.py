
import json
import os
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .data_repository import DataRepository


def safe_json(value):
    try:
        result = json.loads(value) if isinstance(value, str) else {}
        return result if isinstance(result, dict) else {}
    except (ValueError, TypeError):
        return {}


def listing_text(row):
    amenities = safe_json(row.get("amenities_json", "{}"))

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
        " ".join(known_amenities),
    ])


def calculate_kpis(df):
    """Tính KPI trực tiếp từ tập dữ liệu đang phân tích."""

    prices = pd.to_numeric(
        df["rent_vnd_month"], errors="coerce"
    )
    areas = pd.to_numeric(
        df["area_m2"], errors="coerce"
    )

    valid_price = prices[prices > 0]
    valid_area = areas[areas > 0]

    return {
        "sample_size": int(len(df)),
        "average_rent": round(float(valid_price.mean()), 0)
            if len(valid_price) else None,
        "median_rent": round(float(valid_price.median()), 0)
            if len(valid_price) else None,
        "average_area": round(float(valid_area.mean()), 2)
            if len(valid_area) else None,
        "district_counts": {
            str(key): int(value)
            for key, value in df["district"].value_counts().items()
        },
        "room_type_counts": {
            str(key): int(value)
            for key, value in df["room_type"].value_counts().items()
        },
    }


def retrieve_listings(question, df, top_k=6):
    """Truy xuất tin liên quan bằng TF-IDF và cosine similarity."""

    corpus = df.apply(listing_text, axis=1).tolist()

    vectorizer = TfidfVectorizer(
        lowercase=True,
        ngram_range=(1, 2),
        max_features=10000,
    )

    matrix = vectorizer.fit_transform(corpus)
    query_vector = vectorizer.transform([question])

    scores = cosine_similarity(
        query_vector, matrix
    ).flatten()

    top_indices = scores.argsort()[::-1][:top_k]

    results = []

    for index in top_indices:
        if scores[index] <= 0:
            continue

        row = df.iloc[index]

        results.append({
            "listing_id": str(row["listing_id"]),
            "title": str(row["title"]),
            "district": str(row["district"]),
            "room_type": str(row["room_type"]),
            "area_m2": float(row["area_m2"]),
            "rent_vnd_month": float(row["rent_vnd_month"]),
            "similarity": round(float(scores[index]), 4),
        })

    return results


def generate_with_gemini(prompt, api_key=None):
    """Gọi Gemini; trả None nếu không khả dụng."""

    key = api_key or os.getenv("GEMINI_API_KEY")

    if not key:
        return None, "missing_api_key"

    try:
        from google import genai

        client = genai.Client(api_key=key)

        model_name = os.getenv(
            "GEMINI_MODEL", "gemini-2.5-flash"
        )

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
        )

        if not response or not response.text:
            return None, "empty_response"

        return response.text, None

    except Exception as exc:
        return None, type(exc).__name__


def ask_rag_assistant(question, api_key=None, repository=None):
    """Hỏi đáp thị trường dựa trên dữ liệu TV1."""

    repository = repository or DataRepository()
    df = repository.get_room_listings()

    kpis = calculate_kpis(df)
    listings = retrieve_listings(question, df, top_k=6)

    context = {
        "kpis": kpis,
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
            "sample_size": kpis["sample_size"],
            "kpis": kpis,
            "sources": listings,
            "provider": "Gemini",
        }

    return {
        "status": "fallback",
        "answer": (
            "Gemini hiện không khả dụng. Dữ liệu thống kê và "
            "tin liên quan vẫn được truy xuất thành công. "
            "Hãy xem KPI và danh sách nguồn bên dưới."
        ),
        "sample_size": kpis["sample_size"],
        "kpis": kpis,
        "sources": listings,
        "provider": "local_tfidf",
        "fallback_reason": error,
    }


def summarize_slice(filtered_df, kpi_dict, api_key=None):
    """Sinh tóm tắt điều hành 3-5 nhận định."""

    if filtered_df is None or filtered_df.empty:
        return {
            "status": "empty",
            "summary": ["Không có dữ liệu phù hợp để lập báo cáo."],
        }

    prompt = f"""
Bạn là chuyên gia phân tích thị trường phòng trọ.

Hãy viết 3-5 gạch đầu dòng nhận định thị trường bằng tiếng Việt.
Chỉ sử dụng số liệu trong KPI được cung cấp.
Không tự tạo dữ liệu hoặc khẳng định quan hệ nhân quả.
Nếu mẫu nhỏ hoặc thiếu dữ liệu, phải nêu hạn chế.

KPI:
{json.dumps(kpi_dict, ensure_ascii=False, default=str)}

Số bản ghi trong tập dữ liệu: {len(filtered_df)}
"""

    answer, error = generate_with_gemini(prompt, api_key)

    if answer:
        return {
            "status": "success",
            "summary": answer,
            "sample_size": int(len(filtered_df)),
            "provider": "Gemini",
        }

    prices = pd.to_numeric(
        filtered_df["rent_vnd_month"], errors="coerce"
    )
    areas = pd.to_numeric(
        filtered_df["area_m2"], errors="coerce"
    )

    summary = [
        f"Tập dữ liệu gồm {len(filtered_df)} tin đăng.",
        (
            f"Giá thuê trung vị là "
            f"{prices[prices > 0].median():,.0f} VNĐ/tháng."
        ) if (prices > 0).any() else "Không đủ dữ liệu giá thuê.",
        (
            f"Diện tích trung vị là "
            f"{areas[areas > 0].median():.1f} m²."
        ) if (areas > 0).any() else "Không đủ dữ liệu diện tích.",
        "Nhận định chỉ phản ánh tập tin đăng được cung cấp, "
        "không đại diện toàn bộ thị trường.",
    ]

    return {
        "status": "fallback",
        "summary": summary,
        "sample_size": int(len(filtered_df)),
        "provider": "local_statistics",
        "fallback_reason": error,
    }

