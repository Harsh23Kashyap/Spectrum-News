import subprocess,os,time
for n in range(1,4):
 tag='luna_light_r'+str(n)
 env=dict(os.environ,NEWSNERD_BENCH_MODEL='gpt-6-luna',NEWSNERD_BENCH_CONTEXT_DIR='/tmp/nn/contexts/'+tag)
 log=open('/tmp/nn/'+tag+'.server.log','w')
 server=subprocess.Popen(['bash','/tmp/nn/startsrv.sh','8211','1','light','1'],env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
 time.sleep(4)
 result=subprocess.run(['/tmp/nn/venv/bin/python','/tmp/nn/eng/bench/runner.py','8211',tag,'2'],stdout=open('/tmp/nn/'+tag+'.run.log','w'),stderr=subprocess.STDOUT)
 server.terminate();server.wait(timeout=20)
 if result.returncode:raise SystemExit('Incomplete run '+tag+'; resume, do not advance')
 subprocess.run(['/tmp/nn/venv/bin/python','-m','bench.judge_run',tag,'/tmp/nn/contexts/'+tag],cwd='/tmp/nn/eng',stdout=open('/tmp/nn/'+tag+'.judge.log','w'),stderr=subprocess.STDOUT,check=True)
