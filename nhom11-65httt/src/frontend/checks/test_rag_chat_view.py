
from ui.rag_chat_view import _build_source_rows


def test_build_source_rows_with_complete_listing():
    listings = [
        {
            "citation": 1,
            "batch_label": "Đợt 1",
            "listing_id": "ROOM001",
            "title": "Phòng trọ Cầu Giấy",
            "district": "Cầu Giấy",
            "similarity": 0.92,
            "csv_file": "batch_1.csv",
            "csv_record": 10,
            "source_url": "https://example.com/room001",
        }
    ]

    result = _build_source_rows(listings)

    assert len(result) == 1
    assert result[0]["Dẫn chứng"] == "[1]"
    assert result[0]["Đợt"] == "Đợt 1"
    assert result[0]["Mã tin"] == "ROOM001"
    assert result[0]["Tiêu đề"] == "Phòng trọ Cầu Giấy"
    assert result[0]["Khu vực"] == "Cầu Giấy"
    assert result[0]["Độ tương đồng cosine"] == 0.92
    assert result[0]["Tệp CSV"] == "batch_1.csv"
    assert result[0]["Bản ghi CSV"] == 10
    assert result[0]["Nguồn"] == "https://example.com/room001"
