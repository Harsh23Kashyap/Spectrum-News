"""Opt-in translation call spacing, bounded retries and rate-limit cooldown."""
import threading
import time
_lock = threading.Lock()
_next_call = 0.0
_blocked_until = 0.0


def guarded_call(fn):
    global _next_call, _blocked_until
    with _lock:
        if time.monotonic() < _blocked_until:
            raise RuntimeError('Translation cooling down after rate limit')
        for attempt in range(2):
            time.sleep(max(0.0, _next_call - time.monotonic()))
            _next_call = time.monotonic() + 2.0
            try:
                return fn()
            except Exception as exc:
                status = getattr(getattr(exc, 'response', None), 'status_code', None)
                if status == 429 or '429' in str(exc) or 'TooManyRequests' in type(exc).__name__:
                    _blocked_until = time.monotonic() + 60.0
                    raise
                if attempt == 1:
                    raise
                time.sleep(2.0)
