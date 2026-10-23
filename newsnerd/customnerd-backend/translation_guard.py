"""Opt-in translation call spacing, bounded retries and rate-limit cooldown."""
import threading
import time
_lock = threading.Lock()
_next_call = 0.0
_blocked_until = 0.0


def guarded_call(fn):
    global _next_call, _blocked_until
    with _lock:
        if time.monotonic() < _blocked_until:
            raise RuntimeError('Translation cooling down after rate limit')
        for attempt in range(2):
            time.sleep(max(0.0, _next_call - time.monotonic()))
            _next_call = time.monotonic() + 2.0
            try:
                return fn()
            except Exception as exc:
                status = getattr(getattr(exc, 'response', None), 'status_code', None)
                if status == 429 or '429' in str(exc) or 'TooManyRequests' in type(exc).__name__:
                    _blocked_until = time.monotonic() + 60.0
                    raise
                if attempt == 1:
                    raise
                time.sleep(2.0)


def install(api):
    """Apply only in flag-gated local benchmark startup, before main imports API."""
    import os
    if os.environ.get('NEWSNERD_AGENTIC') != '1':
        return
    original = api.translate_text_google
    def translate(text, target_language='en', source_language='auto'):
        # Query input language is explicit, never inferred from ASCII text.
        return original(text, target_language, source_language)
    api.translate_text_google = translate
    prepare = api._prepare_queries_for_source_language
    def prepare_queries(queries, target_language):
        if os.environ.get('NEWSNERD_QUERY_LANGUAGE') == target_language:
            return prepare_noop(queries, target_language)
        return prepare(queries, target_language)
    def prepare_noop(queries, target_language):
        # Scope the original helper's auto-source calls to an explicitly known language.
        # Thread-local avoids changing other simultaneous translation requests.
        query_context.active = True
        try:
            return prepare(queries, target_language)
        finally:
            query_context.active = False
    query_context = threading.local()
    def translate(text, target_language='en', source_language='auto'):
        if getattr(query_context, 'active', False) and source_language == 'auto':
            source_language = os.environ['NEWSNERD_QUERY_LANGUAGE']
        return original(text, target_language, source_language)
    api.translate_text_google = translate
    api._prepare_queries_for_source_language = prepare_queries
    http = api._translate_chunk_google_http
    api._translate_chunk_google_http = lambda *a, **kw: guarded_call(lambda: http(*a, **kw))
    if api.GoogleTranslator is not None:
        cls = api.GoogleTranslator
        class SpacedTranslator(cls):
            def translate(self, *a, **kw):
                return guarded_call(lambda: super(SpacedTranslator, self).translate(*a, **kw))
        api.GoogleTranslator = SpacedTranslator
