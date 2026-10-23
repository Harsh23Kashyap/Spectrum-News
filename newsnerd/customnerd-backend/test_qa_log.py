import os, sqlite3, tempfile
import qa_log

def test_roundtrip(monkeypatch=None):
    d = tempfile.mkdtemp(); p = os.path.join(d, "qa.sqlite3")
    os.environ["QA_LOG_PATH"] = p
    os.environ.pop("QA_LOG_ENABLED", None)
    assert qa_log.log_question_response("what happened?", "an answer") is True
    assert qa_log.log_question_response("q2", {"a": 1}) is True
    rows = sqlite3.connect(p).execute("SELECT question, response FROM qa").fetchall()
    assert rows == [("what happened?", "an answer"), ("q2", '{"a": 1}')]
    cols = [c[1] for c in sqlite3.connect(p).execute("PRAGMA table_info(qa)")]
    assert cols == ["question", "response"]

def test_disabled_and_failure_safe():
    os.environ["QA_LOG_ENABLED"] = "0"
    assert qa_log.log_question_response("x", "y") is False
    os.environ["QA_LOG_ENABLED"] = "1"
    os.environ["QA_LOG_PATH"] = "/nonexistent-dir/qa.sqlite3"
    assert qa_log.log_question_response("x", "y") is False  # no exception


if __name__ == "__main__":
    # Same pattern as the other test_*.py files: runnable with plain python.
    # Restore the env afterwards so the QA_LOG_* settings don't leak.
    saved = {k: os.environ.get(k) for k in ("QA_LOG_PATH", "QA_LOG_ENABLED")}
    try:
        test_roundtrip()
        test_disabled_and_failure_safe()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("qa_log roundtrip and failure-safe PASS")
