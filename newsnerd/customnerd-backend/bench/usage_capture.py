"""Thread-scoped measured OpenAI usage, no pricing guess. Install only at guarded startup."""
import threading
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
