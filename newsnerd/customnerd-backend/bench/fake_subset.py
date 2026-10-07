"""Rerun the same four invented topics without changing frozen core questions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from bench.runner import one

if __name__=='__main__':
    root=Path('/tmp/nn/bench_out/fake_guard_v2');root.mkdir(parents=True,exist_ok=True)
    rows=[line.split('|',1) for line in Path(__file__).with_name('questions17.txt').read_text().splitlines()]
    with ThreadPoolExecutor(2) as pool:
        futures=[pool.submit(one,'http://127.0.0.1:8212',root,n,c,q) for n,(c,q) in enumerate(rows,1) if c=='nocoverage']
        results=[f.result() for f in futures]
    if not all(results):raise SystemExit('Incomplete fake subset, resume same sessions')
