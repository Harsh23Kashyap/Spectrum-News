"""Two-field question/response log for NewsNerd.

Stores only (question, response) in a local SQLite table. Nothing here is
served over HTTP. Disable with QA_LOG_ENABLED=0; move the file with QA_LOG_PATH.
"""
import json
import os
import sqlite3
import threading

_LOCK = threading.Lock()
_DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qa_log.sqlite3")


def _enabled():
    return str(os.getenv("QA_LOG_ENABLED", "1")).strip().lower() not in ("0", "false", "no", "off")


def _path():
    return os.getenv("QA_LOG_PATH", "").strip() or _DEFAULT_PATH


def _as_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False)
    except Exception:
        return str(value)


def log_question_response(question, response):
    """Append one row. Never raises; a logging failure must not break an answer."""
    if not _enabled():
        return False
    try:
        with _LOCK:
            conn = sqlite3.connect(_path(), timeout=10)
            try:
                conn.execute("CREATE TABLE IF NOT EXISTS qa (question TEXT, response TEXT)")
                conn.execute("INSERT INTO qa (question, response) VALUES (?, ?)",
                             (_as_text(question), _as_text(response)))
                conn.commit()
            finally:
                conn.close()
        try:
            os.chmod(_path(), 0o600)
        except OSError:
            pass
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"Warning: qa_log failed: {exc}")
        return False
