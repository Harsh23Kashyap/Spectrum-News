import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
SOURCE=Path(__file__).resolve().parents[1]/'newsnerd/customnerd-backend/groundnews_loader.py'
GOOD={'final_status':'success','outlet':'Reuters','media_bias':{'average':'Center'},'factuality':{'average':'High'},'url':'https://example.invalid/reuters'}
BAD=[[],None,42,{'final_status':'success','outlet':42},{'final_status':'success','outlet':'Other','media_bias':'not rated','factuality':[]},'{malformed']
def load_source(source):
 ns={'__file__':str(SOURCE),'__name__':'test_groundnews'};exec(compile(source,str(SOURCE),'exec'),ns);return ns
def run_case(source,bad):
 ns=load_source(source)
 with tempfile.TemporaryDirectory() as tmp:
  path=Path(tmp)/'outlets.jsonl';lines=[json.dumps(GOOD),bad if isinstance(bad,str) else json.dumps(bad),json.dumps({**GOOD,'outlet':'BBC News'})];path.write_text('\n'.join(lines))
  ns['_resolve_path']=lambda:path
  return ns['_load_dataset']()
class RecordTests(unittest.TestCase):
 def test_bad_rows_preserve_valid_neighbors(self):
  for bad in BAD:
   with self.subTest(bad=bad):
    rows=run_case(SOURCE.read_text(),bad);self.assertEqual(rows['reuters']['factuality'],'High');self.assertEqual(rows['bbc news']['bias'],'Center')
 def test_malformed_rating_stays_unrated(self):
  rows=run_case(SOURCE.read_text(),BAD[4]);self.assertIsNone(rows['other']['bias']);self.assertIsNone(rows['other']['factuality'])
if __name__=='__main__':unittest.main()
