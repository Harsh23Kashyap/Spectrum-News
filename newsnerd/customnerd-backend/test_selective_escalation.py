import os
import unittest
from unittest.mock import patch
import selective_escalation as s

ARTS=[{'source':'a'},{'source':'b'}]
def result(answer='A supported factual answer [1].',evidence=None,**kw):
    return dict(answer=answer,evidence=ARTS if evidence is None else evidence,**kw)

class SelectiveTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,NEWSNERD_AGENTIC='1',NEWSNERD_SELECTIVE_HEAVY='1');self.env.start()
    def tearDown(self):self.env.stop()
    def test_flag_off_no_heavy(self):
        os.environ['NEWSNERD_SELECTIVE_HEAVY']='0'
        r,t=s.run('q',lambda q:result(),lambda *a:self.fail())
        self.assertFalse(t['flag_enabled'])
    def test_abstain_no_heavy(self):
        r,t=s.run('q',lambda q:result('No credible evidence found [1].'),lambda *a:self.fail())
        self.assertEqual(r['evidence'],[]);self.assertNotIn('[1]',r['answer'])
    def test_strong_no_heavy(self):
        r,t=s.run('q',lambda q:result(),lambda *a:self.fail());self.assertEqual(t['escalation_reason'],[])
    def test_all_triggers(self):
        d=s.assess('Factual claim',[{'source':'a'}],confidence=.4,unsupported_key_claim=True,conflict=True)
        self.assertEqual(set(d['reasons']),{'low_confidence','unsupported_key_claim','conflicting_evidence','insufficient_evidence'})
    def test_validated_rescue_and_metrics(self):
        times=iter([0,2,2,5]);logs=[]
        r,t=s.run('q',lambda q:result(evidence=[{'source':'a'}]),lambda q,prev:result(usage={'total_tokens':100,'cost_usd':.001}),validate=lambda r:{'supported':True,'confidence':.9},clock=lambda:next(times),emit=logs.append)
        self.assertTrue(t['rescued']);self.assertEqual(t['selected'],'heavy');self.assertEqual(t['token_delta'],100);self.assertEqual(t['latency_delta_seconds'],3);self.assertEqual(t['cost_delta_usd'],.001);self.assertEqual(len(logs),1)
    def test_unverified_is_not_rescue(self):
        r,t=s.run('q',lambda q:result(evidence=[{'source':'a'}]),lambda *a:result())
        self.assertIsNone(t['rescued']);self.assertIsNone(t['cost_delta_usd']);self.assertEqual(t['selected'],'light')
    def test_failure_fallback(self):
        def fail(*a):raise RuntimeError()
        r,t=s.run('q',lambda q:result(evidence=[{'source':'a'}]),fail)
        self.assertEqual(t['rescue_status'],'heavy_failed');self.assertEqual(t['selected'],'light')

if __name__=='__main__':unittest.main()
