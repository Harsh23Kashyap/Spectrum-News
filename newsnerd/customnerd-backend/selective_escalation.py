"""Flag-gated LIGHT -> one HEAVY pass with auditable, conservative outcome metrics.

Callbacks own retrieval/synthesis and return answer, evidence, and measured usage.
No model self-confidence is inferred from router/category confidence.
"""
import json
import os
import time
import abstention


def assess(answer, evidence, confidence=None, unsupported_key_claim=False, conflict=False):
    """Explicit signals first. Thin evidence is an operational heuristic, not a fact-check."""
    if abstention.is_abstention(answer) or not evidence:
        return {'abstain': True, 'reasons': ['no_credible_evidence']}
    reasons = []
    if conflict:
        reasons.append('conflicting_evidence')
    if unsupported_key_claim:
        reasons.append('unsupported_key_claim')
    if confidence is not None and confidence < .6:
        reasons.append('low_confidence')
    outlets = {a.get('source') for a in evidence if isinstance(a,dict) and a.get('source')}
    if len(evidence) < 2 or len(outlets) < 2:
        reasons.append('insufficient_evidence')
    return {'abstain': False, 'reasons': reasons}


def _cost_delta(light, heavy):
    a, b = light.get('cost_usd'), heavy.get('cost_usd')
    return b if b is not None else None  # additional HEAVY call cost, not fabricated from token count


def run(question, light, heavy, validate=None, clock=time.monotonic, emit=None):
    """light/ heavy(question, previous?) -> {answer,evidence,confidence,usage,...}.
    validate(result)-> {'supported':bool,'confidence':float,...} may be a measured judge.
    Rescue is unknown unless independent validation proves the relevant failure fixed.
    """
    started=clock()
    first=light(question)
    light_seconds=clock()-started
    trace=dict(light_answer=first.get('answer',''), escalation_reason=[], heavy_answer=None,
               rescued=None, rescue_status='not_escalated', light_latency_seconds=light_seconds,
               latency_delta_seconds=0.0, token_delta=None, cost_delta_usd=None,
               final_quality=None, selected='light', flag_enabled=False)
    if os.environ.get('NEWSNERD_AGENTIC') != '1' or os.environ.get('NEWSNERD_SELECTIVE_HEAVY') != '1':
        return first,trace
    trace['flag_enabled']=True
    decision=assess(first.get('answer',''),first.get('evidence') or [],first.get('confidence'),
                    first.get('unsupported_key_claim',False),first.get('conflict',False))
    trace['escalation_reason']=decision['reasons']
    if decision['abstain']:
        trace['selected']='abstain'
        result=dict(first,answer=abstention.clean_answer(first.get('answer','')),evidence=[])
        if emit:emit(trace)
        return result,trace
    if not decision['reasons']:
        if emit:emit(trace)
        return first,trace
    heavy_started=clock()
    try:
        second=heavy(question,first)
        trace['heavy_answer']=second.get('answer','')
        trace['latency_delta_seconds']=clock()-heavy_started
        usage=second.get('usage') or {}
        trace['token_delta']=usage.get('total_tokens')
        trace['cost_delta_usd']=_cost_delta(first.get('usage') or {},usage)
        if abstention.is_abstention(second.get('answer','')):
            trace['selected']='abstain';trace['rescue_status']='not_rescued';trace['rescued']=False
            selected=dict(second,answer=abstention.clean_answer(second.get('answer','')),evidence=[])
        elif validate:
            quality=validate(second);trace['final_quality']=quality
            rescued=bool(quality.get('supported')) and not assess(second.get('answer',''),second.get('evidence') or [],quality.get('confidence'),quality.get('unsupported_key_claim',False),quality.get('conflict',False))['reasons']
            trace['rescued']=rescued;trace['rescue_status']='rescued' if rescued else 'not_rescued'
            selected=second if rescued else first
            trace['selected']='heavy' if rescued else 'light'
        else:
            # Do not call an extra answer a rescue without a quality check.
            selected=first;trace['rescue_status']='unverified';trace['selected']='light'
        if emit:emit(trace)
        return selected,trace
    except Exception as exc:
        trace['latency_delta_seconds']=clock()-heavy_started
        trace['error']=type(exc).__name__;trace['rescued']=False;trace['rescue_status']='heavy_failed'
        if emit:emit(trace)
        return first,trace


def log(trace):
    print('NNESCALATION '+json.dumps(trace,ensure_ascii=False,default=str))
