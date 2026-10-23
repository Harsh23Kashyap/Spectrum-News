import os
import unittest
from unittest.mock import patch,MagicMock
import escalation_live as live
from bench import usage_capture

class LiveTests(unittest.TestCase):
    def test_selected_evidence_used_by_real_helper(self):
        import helper_functions as h
        evidence=[{'source':'old','title':'Old','url':'old'}]
        newer=[{'source':'a','title':'A','url':'a'},{'source':'b','title':'B','url':'b'}]
        synth=MagicMock(side_effect=['Light answer [1].','Heavy answer [1][2].'])
        quality=[dict(supported=False,confidence=.2,unsupported_key_claim=True,conflict=False),dict(supported=True,confidence=.9,unsupported_key_claim=False,conflict=False)]
        with patch.dict(os.environ,NEWSNERD_AGENTIC='1',NEWSNERD_SELECTIVE_HEAVY='1',NEWSNERD_BENCH_MODEL='gpt-6-luna'),patch.object(live,'validate',side_effect=quality),patch.object(live,'retrieve',return_value=newer),patch('selective_escalation.log') as log:
            answer=live.execute('q',evidence,synth,MagicMock())
            self.assertEqual(answer,'Heavy answer [1][2].');self.assertEqual(evidence,newer)
            self.assertEqual(live.selected_for(answer,[{'title':'wrong'}]),newer)
            self.assertEqual(log.call_args.args[0]['selected'],'heavy')
            self.assertTrue(log.call_args.args[0]['rescued'])
            # Citation parser resolves the selected pool, not stale originals.
            with patch.object(h,'get_citation_image_metadata',return_value={}) if hasattr(h,'get_citation_image_metadata') else patch.object(live,'selected_for',wraps=live.selected_for):
                self.assertEqual(live.selected_for(answer,[]),newer)

    def test_failure_preserves_light(self):
        evidence=[{'source':'a','title':'A'}]
        with patch.dict(os.environ,NEWSNERD_AGENTIC='1',NEWSNERD_SELECTIVE_HEAVY='1',NEWSNERD_BENCH_MODEL='gpt-6-luna'),patch.object(live,'validate',return_value=dict(supported=False,confidence=.3,unsupported_key_claim=True,conflict=False)),patch.object(live,'retrieve',side_effect=RuntimeError()),patch('selective_escalation.log'):
            self.assertEqual(live.execute('q',evidence,lambda *a:'Light [1].',MagicMock()),'Light [1].')
            self.assertEqual(evidence,[{'source':'a','title':'A'}])

    def test_usage_tokens(self):
        before=usage_capture.snapshot().get('total_tokens',0)
        usage_capture.add(type('R',(),{'usage':type('U',(),{'prompt_tokens':4,'completion_tokens':2,'total_tokens':6})()})())
        self.assertEqual(usage_capture.snapshot()['total_tokens']-before,6)

    def test_unapproved_startup_rejected(self):
        with patch.dict(os.environ,NEWSNERD_BENCH_MODEL='gpt-4-turbo'):
            with self.assertRaises(RuntimeError):live.execute('q',[],MagicMock(),MagicMock())

if __name__=='__main__':unittest.main()
