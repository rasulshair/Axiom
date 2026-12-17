#!/usr/bin/env python3
"""Run the local matrix, retain raw test reports, and stop at the first failure."""
import json, pathlib, os, re, subprocess, time, xml.etree.ElementTree as ET
from datetime import datetime,timezone
P=pathlib.Path
os.chdir(P(__file__).resolve().parents[1])
logdir=P('metrics/verification')
logdir.mkdir(exist_ok=True,parents=True)
def invoke(args,env,output=None):
    start=time.monotonic()
    run=subprocess.run(args,env=env,capture_output=True,text=True)
    text=(run.stdout+run.stderr).replace(str(P.cwd()),'.')
    if output:
        (logdir/output).write_text(text)
    if run.returncode:
        raise SystemExit(' '.join(args)+'\n'+text[-3000:])
    return {'command':args,'returncode':run.returncode,'seconds':time.monotonic()-start}
records={}
for mode in ('release','debug','gccrelease','gccdebug','asan'):
    print('Verifying',mode,flush=True)
    gcc=mode.startswith('gcc')
    env=dict(os.environ, CC='gcc-13' if gcc else 'clang-18', CXX='g++-13' if gcc else 'clang++-18')
    path=f'build/{mode}'
    log=[]
    log.append(invoke(['cmake','--preset',mode.removeprefix('gcc'),'-B',path],env))
    log.append(invoke(['cmake','--build',path],env))
    log.append(invoke(['ctest','--test-dir',path,'--output-on-failure','--test-output-size-passed','100000','--output-junit','summary.xml'],env,mode+'.log'))
    suite=ET.parse(P(path)/'summary.xml').getroot()
    jobs=suite.findall('testcase')
    if not jobs or any(j.get('status')!='run' for j in jobs):
        raise SystemExit('unexpected test disposition')
    data={'utc':datetime.now(timezone.utc).isoformat(),'commands':log,'compiler':subprocess.check_output([env['CXX'],'--version'],text=True).splitlines()[0],
          'ctest_count':len(jobs),'asan_options':env.get('ASAN_OPTIONS'),'ubsan_options':env.get('UBSAN_OPTIONS')}
    if mode=='release':
        data['unit']=sum('.' in j.get('name') for j in jobs)
        data['lit']=len(list(P('tests/lit').rglob('*.ax')))
        data['negative']=len(list(P('tests/errors').glob('*.ax')))
        data['differential']=len(re.findall(r'(?m)^PASS (?:examples|bench/kernels) ',suite.find("./testcase[@name='differential']/system-out").text))
        data['graph_differential']=len(re.findall(r'(?m)^PASS (?:examples|bench/kernels) ',suite.find("./testcase[@name='graph_differential']/system-out").text))
        data['examples']=len(re.findall(r'(?m)^.*\.ax .* PASS',suite.find("./testcase[@name='examples']/system-out").text))
        for name in ('driver', 'inventory', 'version', 'install_local', 'trials', 'campaigns', 'ir_constants'):
            if suite.find(f"./testcase[@name='{name}']") is None:
                raise SystemExit(f'missing {name} test')
            data[name]=1
        data['checks']=sum(data[k] for k in ('unit','lit','negative','differential','graph_differential','examples',
                                           'driver','inventory','version','install_local','trials', 'campaigns', 'ir_constants'))
        if data['graph_differential'] != data['differential'] or data['differential'] != 5*(len(list(P('examples').glob('*.ax')))+len(list(P('bench/kernels').glob('*.ax')))) or data['examples']==0: raise SystemExit('missing subtest log')
        detail='\n'.join((j.findtext('system-out') or '') for j in jobs).replace(str(P.cwd()),'.')
        (logdir/'release-detail.log').write_text('\n'.join(line.rstrip() for line in detail.splitlines())+'\n')
    records[mode]=data
    (logdir/'matrix.json').write_text(json.dumps(records,indent=2)+'\n')
print('All configurations passed.')
