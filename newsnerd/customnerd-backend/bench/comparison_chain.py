"""One fresh frozen core17 run per config, same code/model; parallel local servers."""
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,subprocess,time
from pathlib import Path
import requests
BASE=Path('/tmp/nn')
CONFIGS=[('compare_off',8220,'0','0'),('compare_light',8221,'1','0'),('compare_selective',8222,'1','1')]
def one(config):
    tag,port,agentic,selective=config
    env=dict(os.environ,NEWSNERD_BENCH_MODEL='gpt-6-luna',NEWSNERD_SELECTIVE_HEAVY=selective,
             NEWSNERD_BENCH_CONTEXT_DIR=str(BASE/'contexts'/tag),NEWSNERD_BENCH_USAGE_LOG=str(BASE/(tag+'.usage.jsonl')))
    server=subprocess.Popen(['bash',str(BASE/'startsrv.sh'),str(port),agentic,'light','1'],env=env,
       stdout=open(BASE/(tag+'.server.log'),'w'),stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL)
    (BASE/(tag+'.pid')).write_text(str(server.pid))
    try:
        for _ in range(60):
            if server.poll() is not None:raise RuntimeError(tag+' server stopped')
            try:
                if requests.get('http://127.0.0.1:'+str(port)+'/docs',timeout=2).status_code==200:break
            except requests.RequestException:pass
            time.sleep(1)
        else:raise RuntimeError(tag+' server startup timeout')
        run=subprocess.run([str(BASE/'venv/bin/python'),str(BASE/'eng/bench/runner.py'),str(port),tag,'2'],
              stdout=open(BASE/(tag+'.run.log'),'w'),stderr=subprocess.STDOUT,env=env)
        if run.returncode:raise RuntimeError(tag+' incomplete; preserve server/session for resume')
        judge=subprocess.run([str(BASE/'venv/bin/python'),'-m','bench.judge_run',tag,env['NEWSNERD_BENCH_CONTEXT_DIR']],
              cwd=BASE/'eng',env=dict(env,NEWSNERD_BENCH_USAGE_LOG=str(BASE/(tag+'.judge_usage.jsonl'))),
              stdout=open(BASE/(tag+'.judge.log'),'w'),stderr=subprocess.STDOUT)
        (BASE/(tag+'.state.json')).write_text(json.dumps(dict(generation_complete=True,judge_complete=judge.returncode==0)))
        return dict(tag=tag,judge_complete=judge.returncode==0)
    finally:
        # Keep a server only for incomplete generation; completed answers need no live session.
        if (BASE/'bench_out'/(tag+'.done')).exists():
            server.terminate()
            try:server.wait(timeout=20)
            except subprocess.TimeoutExpired:server.kill()
def main():
    files=sorted((BASE/'eng').glob('*.py'))+sorted((BASE/'eng/bench').glob('*.py'))
    code_hash=hashlib.sha256(b''.join(p.name.encode()+p.read_bytes() for p in files)).hexdigest()
    (BASE/'comparison.manifest.json').write_text(json.dumps(dict(configs=CONFIGS,model='gpt-6-luna',code_sha256=code_hash,
        source_files={str(p.relative_to(BASE/'eng')):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        corpus=json.loads((BASE/'eng/bench/questions17.manifest.json').read_text()),started=time.time()),indent=2))
    with ThreadPoolExecutor(3) as pool:
        result=list(pool.map(one,CONFIGS))
    (BASE/'comparison.state.json').write_text(json.dumps(result));print(result,flush=True)
if __name__=='__main__':main()
