"""Opt-in local benchmark capture at the actual final-synthesis API boundary."""
import hashlib
import json
import os
from pathlib import Path
import threading
_lock = threading.Lock()


def record(question, messages, evidence, raw_answer=None):
    root = os.environ.get('NEWSNERD_BENCH_CONTEXT_DIR')
    if not root:
        return
    folder = Path(root)
    folder.mkdir(parents=True, exist_ok=True)
    qhash = hashlib.sha256(question.encode()).hexdigest()
    payload = dict(question=question, messages=messages, evidence=str(evidence))
    fingerprint = hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    # Multiple synthesis windows per question have distinct records, never overwrite.
    with _lock:
        path = folder / (qhash + '.' + fingerprint + '.json')
        if raw_answer is not None:
            payload['raw_answer'] = raw_answer
        path.write_text(json.dumps(payload,ensure_ascii=False))
