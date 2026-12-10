"""Load optional ML components only when requested."""
from importlib import import_module

_EXPORTS = {
    "DataRepository": "data_repository", "run_market_analytics": "market_analytics",
    "PriceModel": "price_model", "run_price_model": "price_model",
    "estimate_fair_price": "price_model", "detect_price_anomalies": "anomaly",
    "run_market_clustering": "clustering", "ask_rag_assistant": "rag_chatbot",
    "summarize_slice": "rag_chatbot", "generate_market_report": "report_generator",
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(name)
    value = getattr(import_module(f".{_EXPORTS[name]}", __name__), name)
    globals()[name] = value
    return value
