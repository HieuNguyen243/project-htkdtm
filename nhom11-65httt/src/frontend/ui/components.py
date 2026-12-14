"""HTTP URL validation and Superset readiness checks."""
from urllib.parse import urlparse


def is_safe_http_url(url: str | None) -> bool:
    """Accept only http/https URLs; reject javascript:, data:, or malformed links."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)

def check_superset_health(base_url: str, timeout: float = 1.0) -> bool:
    """Check whether Apache Superset is reachable on the specified base URL."""
    if not is_safe_http_url(base_url):
        return False
    health_url = f"{base_url.rstrip('/')}/health"
    try:
        import urllib.request
        req = urllib.request.Request(
            health_url,
            headers={"User-Agent": "Streamlit-TV4-HealthChecker"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status in (200, 302)
    except Exception:
        return False
