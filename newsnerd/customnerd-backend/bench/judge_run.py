"""Exact-context scored run; fails on incomplete/error answers, never substitutes metadata."""
import argparse
from collections import Counter
import json
from pathlib import Path
from openai import OpenAI
from bench import judge_context
from bench.model_guard import install


def run(root, tag, context_dir, client):
    results=[]
    for n in range(1,18):
        path=root/tag/('%s.json'%n)
        d=json.loads(path.read_text());r=d.get('result')
        if r is None or not r.get('end_output') or 'internal error' in r['end_output'].lower():
            raise ValueError('Invalid answer '+str(path))
        cites=r.get('citations_obj') or []
        if any(not isinstance(c,dict) for c in cites):raise ValueError('Invalid citations '+str(path))
        cache=root/(tag+'.exact.%s.json'%n)
        if cache.exists():row=json.loads(cache.read_text())
        else:
            verdicts=judge_context.judge(r['end_output'],d['q'],context_dir,client) if cites else []
            row=dict(n=n,cat=d['cat'],q=d['q'],cited=bool(cites),claims=len(verdicts),verdicts=verdicts)
            cache.write_text(json.dumps(row))
        results.append(row)
    counts=Counter(v['verdict'] for r in results for v in r['verdicts'])
    summary=dict(tag=tag,n=17,cited=sum(r['cited'] for r in results),claims=sum(counts.values()),counts=dict(counts),fake_polluted=sum(r['cat']=='nocoverage' and r['cited'] for r in results))
    (root/(tag+'.exact.json')).write_text(json.dumps(dict(summary=summary,rows=results)))
    print(json.dumps(summary))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('tag');p.add_argument('contexts',type=Path);p.add_argument('--root',type=Path,default=Path('/tmp/nn/bench_out'));a=p.parse_args()
    install();run(a.root,a.tag,a.contexts,OpenAI(api_key=Path('/tmp/nn/.oai').read_text().strip()))
