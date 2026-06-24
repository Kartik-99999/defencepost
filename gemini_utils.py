"""
gemini_utils.py
Shared helpers for calling the Gemini API resiliently.

The free tier enforces a low requests-per-minute quota (currently 5 RPM for
gemini-2.5-flash). When exceeded, the API raises a 429 that includes a
server-suggested `retry_delay`. These helpers retry with backoff and honour
that delay so transient per-minute limits self-heal instead of failing the run.
"""

import re
import time
import logging

log = logging.getLogger(__name__)


def parse_retry_delay(message: str):
    """Extract the server-suggested retry delay (in seconds) from a 429 error."""
    m = re.search(r"retry_delay\s*\{\s*seconds:\s*(\d+)", message)
    if not m:
        m = re.search(r"retry in (\d+(?:\.\d+)?)\s*s", message, re.IGNORECASE)
    if m:
        return int(float(m.group(1)))
    return None


def is_rate_limit_error(exc) -> bool:
    """True if the exception looks like a 429 / quota / rate-limit error."""
    msg = str(exc).lower()
    return any(s in msg for s in ("429", "quota", "exhaust", "rate limit", "resource_exhausted"))


def generate_with_retry(model, prompt, generation_config, *,
                        max_retries: int = 4, base_delay: int = 20, max_delay: int = 90):
    """
    Call model.generate_content(...) with retry/backoff on 429 rate-limit errors.

    - Honours the server `retry_delay` when present (plus a small buffer).
    - Re-raises non-rate-limit errors immediately.
    - Re-raises the last 429 after exhausting all retries.
    """
    delay = base_delay
    last_exc = None
    for attempt in range(1, max_retries + 1):
        try:
            return model.generate_content(prompt, generation_config=generation_config)
        except Exception as e:  # noqa: BLE001 - we re-raise non-rate-limit errors below
            last_exc = e
            if not is_rate_limit_error(e) or attempt == max_retries:
                raise
            hinted = parse_retry_delay(str(e))
            wait = (hinted + 2) if hinted else delay
            log.warning(f"Gemini rate-limited (429). Attempt {attempt}/{max_retries}; "
                        f"waiting {wait}s before retry...")
            time.sleep(wait)
            delay = min(delay * 2, max_delay)
    if last_exc:
        raise last_exc
