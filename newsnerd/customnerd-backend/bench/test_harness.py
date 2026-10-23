import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from bench import runner, context_capture, judge_context

class HarnessTests(unittest.TestCase):
    def test_timeout_then_resume_uses_same_session(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            response=MagicMock();response.json.return_value={'session_id':'session-one'}
            with patch.object(runner.requests,'post',return_value=response) as post:
                self.assertFalse(runner.one('http://localhost',out,1,'niche','question',timeout=0))
                self.assertFalse((out/'1.json').exists())
                self.assertEqual(json.loads((out/'1.session.json').read_text())['session_id'],'session-one')
                response.json.return_value={'status':'completed','result':{'end_output':'answer','citations_obj':[]}}
                with patch.object(runner.requests,'get',return_value=response):
                    self.assertTrue(runner.one('http://localhost',out,1,'niche','question',timeout=1,poll=0))
                self.assertEqual(post.call_count,1)
                self.assertIsNotNone(json.loads((out/'1.json').read_text())['result'])

    def test_completed_with_null_stays_incomplete(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);runner.save(out/'1.session.json',{'session_id':'old'})
            response=MagicMock();response.json.return_value={'status':'completed','result':None}
            with patch.object(runner.requests,'get',return_value=response),patch.object(runner.time,'sleep'):
                self.assertFalse(runner.one('http://localhost',out,1,'niche','question',timeout=.005,poll=0))
            self.assertFalse((out/'1.json').exists())

    def test_exact_context_roundtrip(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'NEWSNERD_BENCH_CONTEXT_DIR':d}):
            evidence=[{'text':'exact injected passage'}]
            messages=[{'role':'user','content':'Evidence and Claims: '+str(evidence)}]
            context_capture.record('q',messages,evidence,'Answer [1].')
            capture=judge_context.context_for('q','Answer [1].\n\ncoverage',d)
            self.assertEqual(capture['evidence'],str(evidence))
            self.assertEqual(capture['messages'],messages)
            with self.assertRaises(ValueError):judge_context.context_for('q','different answer',d)

    def test_missing_context_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):judge_context.context_for('q','answer',d)

    def test_static_set_hash(self):
        import hashlib
        root=Path(__file__).parent
        manifest=json.loads((root/'questions17.manifest.json').read_text())
        self.assertEqual(manifest['sha256'],hashlib.sha256((root/'questions17.txt').read_bytes()).hexdigest())

if __name__=='__main__':unittest.main()
