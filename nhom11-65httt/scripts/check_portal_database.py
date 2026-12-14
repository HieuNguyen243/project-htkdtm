"""Read-only portal readiness report and local preview of aggregate AI context."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT/"src/backend"))
sys.path.insert(0,str(PROJECT/"src/frontend"))
from config import service_setting
from bi.batch_repository import DatabaseBatchRepository
from providers.market_report import build_report_context,generate_market_commentary,ReportError,report_fingerprint


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gemini",action="store_true",help="Send the previewed aggregate context to Google Gemini once")
    parser.add_argument("--output-dir", type=Path, default=PROJECT/".runtime/reports", help="Directory for generated readiness reports and previews")
    args=parser.parse_args()
    repo=DatabaseBatchRepository()
    batches=repo.list_available_batches()
    report={"checked_at":datetime.now(timezone.utc).isoformat(),"database":"PASS","batches":[],
            "superset":"NOT_CONFIGURED_BY_REQUEST","gemini":"NOT_SENT"}
    for batch in batches:
        rows=repo.get_listings(batch["id"])
        summary=repo.get_raw_summary(batch["id"])
        audit=repo.get_batch_audit(batch["id"])
        report["batches"].append(dict(batch_id=batch["id"],clean=len(rows),raw=summary["count"],
            room=sum(r["price_basis"]=="room" for r in rows),published_at=batch["published_at"],
            import_total=audit["total_rows"],import_accepted=audit["accepted_rows"]))
    batch=repo.get_batch("batch_202612_02_real")
    room=repo.get_listings(batch["id"],{"price_bases":["room"]})
    context=build_report_context(room,"Phân tích thị trường giá thuê",{"price_basis":"room"},"Supabase PostgreSQL")
    context.update({k:batch.get(k) for k in ("batch_id","dataset_version","checksum","raw_checksum","published_at","coverage_note")})
    model=service_setting("GEMINI_MODEL","gemini-3.5-flash-lite")
    preview={"destination":f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
             "method":"POST","model":model,"context":context}
    docs=args.output_dir.resolve()
    docs.mkdir(parents=True,exist_ok=True)
    (docs/"gemini_request_preview.json").write_text(json.dumps(preview,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report["gemini_context_fingerprint"]=report_fingerprint(context,model)
    report["gemini_key_configured"]=bool(service_setting("GEMINI_API_KEY"))
    if args.gemini:
        try:
            result=generate_market_commentary(context,service_setting("GEMINI_API_KEY"),model)
            report.update(gemini="PASS",gemini_result=result)
        except ReportError as exc:
            report.update(gemini="EXTERNAL_SERVICE_ERROR",gemini_message=str(exc))
    (docs/"portal_database_live_check.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="gemini_result"},ensure_ascii=True,indent=2))


if __name__=="__main__":
    main()
