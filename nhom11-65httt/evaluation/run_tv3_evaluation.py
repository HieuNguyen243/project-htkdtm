
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "backend"))

from ai import (
    run_market_analytics,
    run_price_model,
    detect_price_anomalies,
    run_market_clustering,
    generate_market_report,
)


def main():
    print("=== TV3 MARKET ANALYTICS EVALUATION ===")

    print("\n[1] MARKET ANALYTICS")
    market = run_market_analytics()
    print("Total listings:", market["overview"]["total_listings"])

    print("\n[2] PRICE MODEL")
    price = run_price_model()
    print("Random Forest:", price["random_forest"])
    print("Baseline:", price["baseline"])

    print("\n[3] PRICE ANOMALY")
    anomaly = detect_price_anomalies()
    print("Evaluated:", anomaly["total_evaluated"])
    print("Potential bargains:", anomaly["bargain_count"])
    print("Potential overpriced:", anomaly["overpriced_count"])

    print("\n[4] MARKET CLUSTERING")
    clustering = run_market_clustering()
    print("Selected K:", clustering["selected_k"])
    print("Silhouette:", clustering["selected_silhouette"])

    print("\n[5] AI MARKET REPORT")
    report = generate_market_report()

    output = {
        "market_analytics": market,
        "price_model": price,
        "price_anomalies": anomaly,
        "market_clustering": clustering,
        "market_report": report,
    }

    output_dir = ROOT / "evaluation" / "results"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "tv3_market_report.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(
            output,
            f,
            ensure_ascii=False,
            indent=2,
            default=str
        )

    print("\n=== EVALUATION COMPLETED ===")
    print("Saved:", output_file)


if __name__ == "__main__":
    main()
