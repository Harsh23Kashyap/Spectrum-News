import os
import subprocess
import sys
import unittest
from unittest.mock import patch
from bench import model_guard

class GuardTests(unittest.TestCase):
    def test_invalid_startup(self):
        with patch.dict(os.environ, {'NEWSNERD_BENCH_MODEL':'gpt-4-turbo'}):
            with self.assertRaises(RuntimeError):model_guard.install()

    def test_boundary_blocks_without_network(self):
        from openai.resources.chat.completions import Completions
        with patch.object(Completions,'create',return_value='mock') as original,patch.dict(os.environ,{'NEWSNERD_BENCH_MODEL':'gpt-6-luna'}):
            self.assertEqual(model_guard.install(),'gpt-6-luna')
            with self.assertRaises(RuntimeError):Completions.create(None,model='gpt-4-turbo',messages=[])
            self.assertEqual(Completions.create(None,model='gpt-6-luna',messages=[],temperature=.7,top_p=1),'mock')
            self.assertEqual(original.call_count,1)
            self.assertNotIn("temperature",original.call_args.kwargs)
            self.assertNotIn("top_p",original.call_args.kwargs)

    def test_server_rejects_before_backend_import(self):
        env=dict(os.environ,NEWSNERD_BENCH_MODEL='gpt-6-astra')
        p=subprocess.run([sys.executable,'-m','bench.serve','8999'],env=env,capture_output=True,text=True)
        self.assertNotEqual(p.returncode,0)
        self.assertIn('refused non-approved model',p.stderr)
        self.assertNotIn('Uvicorn running',p.stderr)

if __name__=='__main__':unittest.main()
