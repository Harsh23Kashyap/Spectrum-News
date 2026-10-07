"""Resumable benchmark. Timeouts retain session IDs and never count as answers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import time
import requests


def save(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False))
    tmp.replace(path)


def one(base_url, out, n, category, question, timeout=480, poll=6):
    final = out / ('%s.json' % n)
    state_path = out / ('%s.session.json' % n)
    if final.exists():
        old = json.loads(final.read_text())
        if old.get('result') is not None:
            return True
        final.rename(out / ('%s.invalid.json' % n))
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    if not state.get('session_id'):
        r = requests.post(base_url + '/process_detailed_combined_query', data=dict(user_query=question, search_pubmed='true', search_pmid='false', search_pdf='false', source_language='english', factuality='high_or_very_high', recency_days_max='14'), timeout=60)
        r.raise_for_status()
        session_id = r.json().get('session_id')
        if not session_id:
            raise ValueError('No session ID returned')
        state = dict(session_id=session_id, cat=category, q=question, status='running')
        save(state_path, state)  # Persist before first poll.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        r = requests.get(base_url + '/session_result', params={'session_id':state['session_id']}, timeout=30)
        r.raise_for_status()
        value = r.json()
        state['status'] = value.get('status')
        save(state_path, state)
        if value.get('status') == 'completed' and value.get('result') is not None:
            save(final, dict(cat=category, q=question, session_id=state['session_id'], result=value['result']))
            return True
        if value.get('status') in ('failed', 'error'):
            return False
        time.sleep(poll)
    state['status'] = 'incomplete_timeout'
    save(state_path, state)
    return False


def run(port, tag, parallel, root):
    questions = Path(__file__).with_name('questions17.txt')
    manifest = json.loads(Path(__file__).with_name('questions17.manifest.json').read_text())
    if hashlib.sha256(questions.read_bytes()).hexdigest() != manifest['sha256']:
        raise ValueError('Frozen question set changed; version it explicitly')
    rows = [line.split('|',1) for line in questions.read_text().splitlines() if line.strip()]
    out = root / tag
    out.mkdir(parents=True, exist_ok=True)
    done = root / (tag + '.done')
    done.unlink(missing_ok=True)
    with ThreadPoolExecutor(parallel) as pool:
        futures = [pool.submit(one, 'http://127.0.0.1:%s'%port, out, n, c, q) for n,(c,q) in enumerate(rows,1)]
        results = [f.result() for f in futures]
    if all(results):
        done.write_text('done\n')
    else:
        print('INCOMPLETE: resume with the same port/tag; no new sessions for pending questions')
    return all(results)

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('port',type=int);p.add_argument('tag');p.add_argument('parallel',type=int,nargs='?',default=2);p.add_argument('--root',type=Path,default=Path('/tmp/nn/bench_out'))
    a=p.parse_args();raise SystemExit(0 if run(a.port,a.tag,a.parallel,a.root) else 2)
