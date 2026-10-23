"""Hard benchmark model allowlist, checked at startup and at each OpenAI call."""
import os
APPROVED = frozenset(('gpt-6-luna', 'gpt-6.1-sol'))


def install():
    model = os.environ.get('NEWSNERD_BENCH_MODEL', 'gpt-6-luna')
    if model not in APPROVED:
        raise RuntimeError('Benchmark refused non-approved model: ' + model)
    os.environ['NEWSNERD_BENCH_MODEL'] = model
    from openai.resources.chat.completions import Completions
    original = Completions.create
    if getattr(original, '_cheap_guard', False) is True:
        return model
    def guarded(self, *args, **kwargs):
        selected = kwargs.get('model')
        if selected not in APPROVED:
            raise RuntimeError('Benchmark blocked non-approved API model: ' + str(selected))
        # Approved reasoning models accept default sampling only.
        kwargs.pop('temperature', None)
        kwargs.pop('top_p', None)
        response = original(self, *args, **kwargs)
        from bench.usage_capture import add
        add(response)
        return response
    guarded._cheap_guard = True
    Completions.create = guarded
    return model
