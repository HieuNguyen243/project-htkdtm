
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src" / "backend"))

from recommender import recommend
from recommender.filters import filter_listings
from evaluation.baseline import rent_only_baseline
from evaluation.metrics import (
    constraint_violation_rate,
    ndcg_at_k,
    coverage_rate,
    mean_recommendation_count
)


def load_json(path):
    """Đọc dữ liệu JSON từ file."""
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay file: {path}")

    return json.loads(path.read_text(encoding="utf-8"))


def main():
    # Đọc dữ liệu
    listings = load_json(ROOT / "fixtures" / "sample_listings.json")
    prefs = load_json(ROOT / "fixtures" / "sample_preferences.json")
    config = load_json(ROOT / "config" / "default_config.json")

    # Đo thời gian chạy thuật toán
    start_time = perf_counter()
    result = recommend(listings, prefs, config)
    runtime_ms = (perf_counter() - start_time) * 1000

    # Lọc cùng tập phòng đủ điều kiện cho Baseline
    eligible_listings, rejected_listings = filter_listings(
        listings, prefs
    )

    baseline = rent_only_baseline(
        eligible_listings,
        prefs["top_k"]
    )

    recommendations = result["recommendations"]

    # Các chỉ số đánh giá
    violation_rate = constraint_violation_rate(
        recommendations, prefs
    )

    profile_results = [recommendations]

    coverage = coverage_rate(profile_results)
    mean_count = mean_recommendation_count(profile_results)

    # Chỉ tính NDCG nếu có nhãn relevance độc lập
    labels_path = ROOT / "fixtures" / "relevance_labels.json"

    if labels_path.exists():
        relevance_labels = load_json(labels_path)
        ranked_ids = [
            row["listing_id"] for row in recommendations
        ]
        ndcg = ndcg_at_k(
            ranked_ids,
            relevance_labels,
            k=5
        )
    else:
        ndcg = None

    # In kết quả thuật toán
    print("\n=== THUẬT TOÁN ĐỀ XUẤT ===")

    for row in recommendations:
        print(row["listing_id"], row["score"])

    print("Tổng số phòng đầu vào:", result["total_input"])
    print("Số phòng đủ điều kiện:", result["eligible_count"])
    print("Số phòng bị loại:", result["rejected_count"])

    # In Baseline
    print("\n=== BASELINE: GIÁ THUÊ TĂNG DẦN ===")

    for row in baseline:
        print(row["listing_id"], row["price_vnd"])

    # In các chỉ số đánh giá
    print("\n=== CÁC CHỈ SỐ ĐÁNH GIÁ ===")
    print(f"Constraint Violation Rate: {violation_rate:.2%}")
    print(f"Coverage (tỷ lệ hồ sơ có kết quả): {coverage:.2%}")
    print(f"Mean Recommendation Count: {mean_count:.2f}")
    print(f"Runtime: {runtime_ms:.3f} ms")

    if ndcg is None:
        print("NDCG@5: Chưa tính (chưa có nhãn relevance độc lập)")
    else:
        print(f"NDCG@5: {ndcg:.4f}")

    print("\n=== KIỂM TRA TẬP DỮ LIỆU ===")
    print("Số phòng đủ điều kiện dùng cho Baseline:", len(eligible_listings))
    print("Số phòng bị loại khỏi Baseline:", len(rejected_listings))


if __name__ == "__main__":
    main()
