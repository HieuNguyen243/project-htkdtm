
import math


def constraint_violation_rate(recommendation_rows, preferences):
    """
    Tỷ lệ phòng được đề xuất nhưng vi phạm ít nhất một
    điều kiện cứng. Sử dụng chính bộ lọc của hệ thống.
    """
    from recommender.filters import filter_listings

    if not recommendation_rows:
        return 0.0

    violations = 0

    for row in recommendation_rows:
        listing = row.get("listing", row)
        eligible, _ = filter_listings([listing], preferences)

        if not eligible:
            violations += 1

    return violations / len(recommendation_rows)


def ndcg_at_k(ranked_ids, relevance_labels, k=5):
    """
    Tính NDCG@K từ nhãn relevance độc lập 0-3.
    Trả về None nếu không có nhãn liên quan.
    """
    if not relevance_labels or k <= 0:
        return None

    for label in relevance_labels.values():
        if not isinstance(label, int) or isinstance(label, bool) or not 0 <= label <= 3:
            raise ValueError("Relevance label phải là số nguyên từ 0 đến 3.")

    def dcg(ids):
        return sum(
            (2 ** relevance_labels.get(item_id, 0) - 1)
            / math.log2(rank + 1)
            for rank, item_id in enumerate(ids[:k], start=1)
        )

    ideal_ids = sorted(
        relevance_labels,
        key=lambda item_id: relevance_labels[item_id],
        reverse=True
    )

    idcg = dcg(ideal_ids)

    if idcg == 0:
        return None

    return dcg(ranked_ids) / idcg


def coverage_rate(profile_results):
    """
    Tỷ lệ hồ sơ người dùng nhận được ít nhất một kết quả.
    """
    if not profile_results:
        return 0.0

    return sum(bool(rows) for rows in profile_results) / len(profile_results)


def mean_recommendation_count(profile_results):
    """
    Số lượng kết quả đề xuất trung bình trên mỗi hồ sơ.
    """
    if not profile_results:
        return 0.0

    return sum(len(rows) for rows in profile_results) / len(profile_results)
