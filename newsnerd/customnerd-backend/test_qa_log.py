import os
import sqlite3
import tempfile
from contextlib import contextmanager

import qa_log


@contextmanager
def log_env(path=None, enabled=None):
    old_path = os.environ.get("QA_LOG_PATH")
    old_enabled = os.environ.get("QA_LOG_ENABLED")
    try:
        if path is None:
            os.environ.pop("QA_LOG_PATH", None)
        else:
            os.environ["QA_LOG_PATH"] = path
        if enabled is None:
            os.environ.pop("QA_LOG_ENABLED", None)
        else:
            os.environ["QA_LOG_ENABLED"] = enabled
        yield
    finally:
        if old_path is None:
            os.environ.pop("QA_LOG_PATH", None)
        else:
            os.environ["QA_LOG_PATH"] = old_path
        if old_enabled is None:
            os.environ.pop("QA_LOG_ENABLED", None)
        else:
            os.environ["QA_LOG_ENABLED"] = old_enabled


def test_roundtrip():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "qa.sqlite3")
        with log_env(path=path):
            assert qa_log.log_question_response("what happened?", "an answer") is True
            assert qa_log.log_question_response("q2", {"a": 1}) is True
        conn = sqlite3.connect(path)
        try:
            rows = conn.execute("SELECT question, response FROM qa").fetchall()
            cols = [c[1] for c in conn.execute("PRAGMA table_info(qa)")]
        finally:
            conn.close()
    assert rows == [("what happened?", "an answer"), ("q2", '{"a": 1}')]
    assert cols == ["question", "response"]


def test_disabled_and_failure_safe():
    with log_env(enabled="0"):
        assert qa_log.log_question_response("x", "y") is False
    with log_env(path="/nonexistent-dir/qa.sqlite3", enabled="1"):
        assert qa_log.log_question_response("x", "y") is False


if __name__ == "__main__":
    test_roundtrip()
    print("PASS test_roundtrip")
    test_disabled_and_failure_safe()
    print("PASS test_disabled_and_failure_safe")
