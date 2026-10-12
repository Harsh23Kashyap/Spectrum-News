import json,subprocess,sys,logging
from test_groundnews_records import SOURCE,BAD,run_case
logging.disable(logging.CRITICAL)
BASE='1dc6af3becfd778a150496e4a8cb0234bbb47c2b'
if len(sys.argv)>1:
 s=subprocess.check_output(['git','show',BASE+':newsnerd/customnerd-backend/groundnews_loader.py'],text=True) if sys.argv[1]=='before' else SOURCE.read_text()
 print(json.dumps([all(key in run_case(s,bad) for key in ['reuters','bbc news']) for bad in BAD]))
else:
 print('| Run | Before neighbor-preservation cases | After neighbor-preservation cases |\n| --- | --- | --- |')
 for i in range(1,21):
  b=json.loads(subprocess.check_output([sys.executable,__file__,'before'],text=True));a=json.loads(subprocess.check_output([sys.executable,__file__,'after'],text=True));assert sum(b)==1 and all(a);print(f'| {i} | 1/6 | 6/6 |')
