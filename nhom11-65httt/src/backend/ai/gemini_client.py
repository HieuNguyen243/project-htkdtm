"""Bounded Gemini text generation used by the CSV chatbot."""
import json
import os
import re
import socket
import urllib.request
from urllib.error import HTTPError, URLError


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
    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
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
