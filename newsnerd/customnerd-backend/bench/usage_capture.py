"""Thread-scoped measured OpenAI usage, no pricing guess. Install only at guarded startup."""
import threading
import json
import os
import time
_lock=threading.Lock()
_local=threading.local()


def snapshot():
    return dict(getattr(_local,'usage',{}))


def add(response):
    usage=getattr(response,'usage',None)
    if usage:
        current=snapshot()
        for k in ['prompt_tokens','completion_tokens','total_tokens']:
            current[k]=current.get(k,0)+int(getattr(usage,k,0) or 0)
        _local.usage=current
        path=os.environ.get('NEWSNERD_BENCH_USAGE_LOG')
        if path:
            row=dict(ts=time.time(),thread=threading.get_ident(),model=getattr(response,'model',None),
                     usage={k:int(getattr(usage,k,0) or 0) for k in ['prompt_tokens','completion_tokens','total_tokens']})
            with _lock,open(path,'a') as handle:
                handle.write(json.dumps(row)+'\n')
