import os
import re
import time
from google import genai

_quota_cooldown_until = 0.0


def get_gemini_model() -> str:
    """Return the configured Gemini model from GEMINI_MODEL env var."""
    return os.getenv("GEMINI_MODEL", "gemini-flash-latest").strip() or "gemini-flash-latest"


def _classify_error(msg: str) -> str:
    lower = msg.lower()
    if "404" in msg or "not_found" in lower or "not found" in lower:
        return "MODEL_NOT_FOUND"
    if "401" in msg or "403" in msg or "api_key" in lower or "permission" in lower or "unauthorized" in lower:
        return "AUTH_ERROR"
    if "429" in msg or "quota" in lower or "rate limit" in lower or "resource_exhausted" in lower:
        return "RATE_LIMITED"
    if "503" in msg or "unavailable" in lower or "overloaded" in lower:
        return "SERVICE_UNAVAILABLE"
    if "timeout" in lower or "timed out" in lower or "504" in msg or "deadline_exceeded" in lower:
        return "TIMEOUT"
    return "UNKNOWN"


def _extract_retry_delay(msg: str) -> float:
    m = re.search(r"retry(?:Delay| in)\s*[:=]?\s*'?(\d+(?:\.\d+)?)s", msg, re.IGNORECASE)
    return float(m.group(1)) if m else 0.0


def generate_gemini_content(prompt: str, max_retries: int = 2, base_delay: float = 0.5) -> str:
    """
    Call Gemini API using the configured GEMINI_MODEL with bounded exponential backoff,
    retryDelay awareness, and a short quota cooldown so repeated calls don't stall.
    """
    global _quota_cooldown_until

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_gemini_api_key_here":
        raise RuntimeError("GEMINI_API_KEY is not configured.")

    now = time.time()
    if now < _quota_cooldown_until:
        raise RuntimeError("Gemini quota cooldown active; skipping to heuristic fallback.")

    model_name = get_gemini_model()
    client = genai.Client(api_key=api_key, http_options={"timeout": 12000})

    for attempt in range(max_retries + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            return (response.text or "").strip()
        except Exception as e:
            msg = str(e)
            err_type = _classify_error(msg)

            if err_type in ("MODEL_NOT_FOUND", "AUTH_ERROR"):
                print(f"[Gemini Error - {err_type}] '{model_name}' failed (no retry): {msg}")
                raise

            if err_type == "RATE_LIMITED":
                retry_delay = _extract_retry_delay(msg)
                if retry_delay > 3.0:
                    _quota_cooldown_until = time.time() + min(retry_delay, 30.0)
                    print(f"[Gemini Quota Cooldown] retryDelay={retry_delay:.1f}s > 3s; activating fallback immediately.")
                    raise

            if err_type in ("SERVICE_UNAVAILABLE", "RATE_LIMITED", "TIMEOUT") and attempt < max_retries:
                delay = base_delay * (2 ** attempt)
                print(f"[Gemini Retry {attempt + 1}/{max_retries} - {err_type}] '{model_name}' retrying in {delay:.1f}s...")
                time.sleep(delay)
                continue

            print(f"[Gemini Error - {err_type}] '{model_name}' failed after {attempt + 1} attempt(s): {msg}")
            raise
