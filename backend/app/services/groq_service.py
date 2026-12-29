"""Groq chat completions (https://console.groq.com/docs/api-reference).

The API key is read from the server environment (GROQ_API_KEY / backend/.env) and is sent only in
the Authorization header - never in a URL, never logged, never sent to the browser.
"""
import http.client
import json
import logging
import time
import urllib.error
import urllib.request

from app.config import settings
from app.services.ai_provider import AIError

logger = logging.getLogger("edutrack.groq")

API_URL = "https://api.groq.com/openai/v1/chat/completions"
# Structured output support differs by model (console.groq.com/docs/structured-outputs).
STRICT_MODELS = {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}
BEST_EFFORT_MODELS = {"openai/gpt-oss-safeguard-20b", "qwen/qwen3.8-27b", "meta-models/muse-spark-open"}
REASONING_EFFORT_MODELS = {"openai/gpt-oss-120b", "openai/gpt-oss-20b"}
MAX_ATTEMPTS = 3
MAX_WAIT = 30         # longest rate-limit pause, in seconds, worth sitting through
MAX_TOTAL = 50        # no new attempt after this long: the browser gives up at 120 s


class _Retry(Exception):
    def __init__(self, message: str, wait: float = 1, attempts: int = MAX_ATTEMPTS):
        super().__init__(message)
        self.wait, self.attempts = wait, attempts


def is_configured() -> bool:
    return bool(settings.GROQ_API_KEY.strip())


def model_name() -> str:
    return settings.GROQ_MODEL.strip()


def input_budget_chars() -> int:
    """Text that fits beside the reply budget in one minute's tokens (about 3.5 characters each)."""
    return max(4000, int((settings.GROQ_TPM - settings.GROQ_MAX_TOKENS) * 3.5))


def _body(system: str, user: str, schema: dict, name: str) -> dict:
    model = model_name()
    body = {"model": model, "temperature": 0.2, "max_completion_tokens": settings.GROQ_MAX_TOKENS}
    if model in STRICT_MODELS or model in BEST_EFFORT_MODELS:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": name, "strict": model in STRICT_MODELS, "schema": schema}}
    else:      # any other model: plain JSON mode, with the shape spelled out in the prompt
        body["response_format"] = {"type": "json_object"}
        system += "\n\nReturn one JSON object matching this JSON Schema:\n" + json.dumps(schema)
    if model in REASONING_EFFORT_MODELS:
        body["reasoning_effort"] = settings.GROQ_REASONING_EFFORT
        body["include_reasoning"] = False
    body["messages"] = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    return body


def _seconds(value, default: float) -> float:
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return default


def _http_failure(exc: urllib.error.HTTPError):
    """Turns an HTTP status into a message for the manager. Groq's own text is not passed on."""
    try:
        code = json.loads(exc.read().decode("utf-8"))["error"].get("code") or ""
    except Exception:
        code = ""
    logger.warning("Groq request failed: HTTP %s %s", exc.code, code)
    if exc.code == 401:
        return AIError("Groq rejected the API key. Check GROQ_API_KEY in backend/.env.")
    if exc.code == 403:
        return AIError(f"Groq refused the request. Check that this key may use the model {model_name()}.")
    if exc.code == 404:
        return AIError(f"Groq has no model '{model_name()}' for this account. Check GROQ_MODEL.")
    if exc.code == 413:
        return AIError("This request is bigger than your Groq tokens-per-minute limit. "
                       "Draft for fewer people or shorten the note.")
    if exc.code == 429:
        wait = _seconds(exc.headers.get("retry-after") if exc.headers else None, 5)
        pause = f"{int(wait // 60) + 1} minutes" if wait >= 90 else f"{int(wait) + 1} seconds"
        return _Retry(f"Groq rate limit reached. Wait {pause} and try again.", wait)
    if exc.code == 400 and code == "json_validate_failed":
        return _Retry("Groq could not produce a draft in the required format. Try again, or draft for fewer people.")
    if exc.code in (498, 500, 502, 503, 504):
        return _Retry(f"Groq is busy or unavailable (HTTP {exc.code}). Try again shortly.", 2)
    return AIError(f"Groq did not accept the request (HTTP {exc.code}). Check GROQ_MODEL and settings.")


def _call(body: dict):
    """One request, returning the parsed JSON answer."""
    request = urllib.request.Request(
        API_URL, data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "od-ai-hub/1.0",
                 "Authorization": f"Bearer {settings.GROQ_API_KEY.strip()}"})
    try:
        with urllib.request.urlopen(request, timeout=settings.GROQ_TIMEOUT) as response:
            reply = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise _http_failure(exc)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Could not reach Groq: %s", type(exc).__name__)
        raise _Retry(f"Could not reach Groq ({type(exc).__name__}). Try again.", 1, attempts=2)
    except (ValueError, http.client.HTTPException):
        raise _Retry("Groq returned an unreadable answer.")
    try:
        choice = reply["choices"][0]
        content = (choice["message"].get("content") or "").strip()
        finished = choice.get("finish_reason")
    except (KeyError, IndexError, TypeError, AttributeError):
        raise _Retry("Groq returned an unreadable answer.")
    if finished == "length":
        raise AIError("Groq's answer was cut off. Draft for fewer people, or raise GROQ_MAX_TOKENS.")
    if not content:
        raise _Retry("Groq returned an empty answer.")
    if content.startswith("```"):
        content = content.strip("`").removeprefix("json").strip()
    try:
        return json.loads(content)
    except ValueError:
        raise _Retry("Groq returned an answer that is not valid JSON.")


def generate_json(system: str, user: str, schema: dict, name: str = "answer"):
    if not is_configured():
        raise AIError("GROQ_API_KEY is not set on the server.")
    body = _body(system, user, schema, name)
    started = time.monotonic()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return _call(body)
        except _Retry as failure:
            if (attempt >= failure.attempts or failure.wait > MAX_WAIT
                    or time.monotonic() - started + failure.wait > MAX_TOTAL):
                raise AIError(str(failure))
            time.sleep(failure.wait)
