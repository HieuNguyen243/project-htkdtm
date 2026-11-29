
from .data_repository import DataRepository
from .market_analytics import MarketAnalytics
from .rag_chatbot import summarize_slice, calculate_kpis


def generate_market_report(api_key=None, repository=None):
    repository = repository or DataRepository()
    analytics = MarketAnalytics(repository)

    df = repository.get_room_listings()

    market_data = analytics.run_market_analytics()
    kpis = calculate_kpis(df)

    executive_summary = summarize_slice(
        df, kpis, api_key=api_key
    )

    return {
        "report_title": "Báo cáo phân tích thị trường phòng trọ",
        "data_source": "TV1 - listings.csv",
        "sample_size": len(df),
        "market_overview": market_data["overview"],
        "district_analysis": market_data["by_district"],
        "room_type_analysis": market_data["by_room_type"],
        "area_analysis": market_data["by_area"],
        "amenity_analysis": market_data["amenities"],
        "price_per_m2": market_data["price_per_m2"],
        "executive_summary": executive_summary,
        "limitations": [
            "Dữ liệu phản ánh các tin đăng thu thập được, "
            "không đại diện toàn bộ thị trường.",
            "Tin đăng chưa được xác minh tình trạng còn phòng.",
            "Vị trí chỉ có độ tin cậy cấp khu vực.",
            "Không đủ cơ sở kết luận xu hướng giá theo thời gian.",
            "Tiện ích chưa khai báo được xem là chưa rõ, "
            "không phải không có.",
        ],
    }


if __name__ == "__main__":
    import json
    print(json.dumps(
        generate_market_report(),
        ensure_ascii=False,
        indent=2,
        default=str
    ))

