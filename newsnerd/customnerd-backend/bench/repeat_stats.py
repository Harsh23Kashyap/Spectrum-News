"""Run means and descriptive run-level bootstrap CIs; not independent claim-level CIs."""
import argparse
import json
from pathlib import Path
import random
import statistics


def summarize(paths):
    runs=[json.loads(Path(p).read_text())['summary'] for p in paths]
    metrics={k:[] for k in ['cited_fraction','supported','partial','unsupported','fake_pollution']}
    for r in runs:
        metrics['cited_fraction'].append(r['cited']/r['n'])
        metrics['fake_pollution'].append(r['fake_polluted']/4)
        for k in ['supported','partial','unsupported']:
            if not r['claims']:raise ValueError('Zero claims cannot yield support rate')
            metrics[k].append(r['counts'].get(k,0)/r['claims'])
    rng=random.Random(17);out={'runs':len(runs),'ci_method':'95% run-level percentile bootstrap, 10000 resamples; n=3 is weak descriptive uncertainty, not a release test','metrics':{}}
    for k,values in metrics.items():
        means=sorted(statistics.mean(rng.choices(values,k=len(values))) for _ in range(10000))
        out['metrics'][k]={'mean':statistics.mean(values),'min':min(values),'max':max(values),'ci95':[means[249],means[9749]],'per_run':values}
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('paths',nargs='+');a=p.parse_args();print(json.dumps(summarize(a.paths),indent=2))
