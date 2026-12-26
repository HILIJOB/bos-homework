from pathlib import Path
import subprocess,os,json,pwd,grp,time,shutil
R=Path('/root/hw2');R.mkdir(mode=0o700,exist_ok=True)
def run(*a,**kw):return subprocess.run(a,check=True,text=True,**kw)
def put(p,s,mode=0o644):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s);p.chmod(mode)
for u in ['hw2_reader','hw2_outsider','hw2svc','hw2builder']:
 try:pwd.getpwnam(u)
 except KeyError:run('useradd','-m','-s','/bin/bash',u)
run('usermod','-aG','hw2_reader','hw2svc')
for p in ['/var/lib/hw2','/var/lib/hw2/spool','/var/log/journal','/etc/hw2','/root/hw2/profiles'] :Path(p).mkdir(parents=True,exist_ok=True)
run('chown','hw2svc:hw2svc','/var/lib/hw2');run('chmod','755','/var/lib/hw2')
put('/etc/hw2/secret','HW2_TEST_SECRET_ONLY\n');run('chown','root:hw2_reader','/etc/hw2/secret')
run('chown','root:hw2_reader','/var/lib/hw2/spool')
put('/usr/local/bin/hw2-operation','#!/bin/sh\nprintf "HW2_OPERATION_OK uid=%s\\n" "$(id -u)"\n',0o755);run('chown','root:hw2_reader','/usr/local/bin/hw2-operation')
put('/usr/local/libexec/hw2-service','''#!/usr/bin/python3
import os,time,json
from pathlib import Path
while True:
 p=Path('/tmp/hw2-private-marker');p.write_text('HW2_MARKER')
 try:Path('/etc/hw2-runtime-probe').write_text('HW2_PROBE');canwrite=True
 except OSError:canwrite=False
 nnp=next(l.split(':')[1].strip() for l in Path('/proc/self/status').read_text().splitlines() if l.startswith('NoNewPrivs:'))
 state={'uid':os.getuid(),'pid':os.getpid(),'nnp':nnp,'etc_write':canwrite,'private_marker':str(p),'time_ns':time.time_ns()}
 Path('/var/lib/hw2/runtime.json').write_text(json.dumps(state))
 print(json.dumps(state),flush=True)
 time.sleep(1)
''',0o755)
put('/etc/systemd/system/hw2-control.service','''[Unit]
Description=Homework rollback profile control
After=local-fs.target
[Service]
ExecStart=/usr/local/libexec/hw2-service
Restart=on-failure
[Install]
WantedBy=multi-user.target
''')
put(R/'control.py',r'''#!/usr/bin/python3
from pathlib import Path
import sys,subprocess,os,json,time,stat,hashlib
R=Path('/root/hw2');unit='hw2-control.service'
def cmd(*args,check=True):return subprocess.run(args,text=True,capture_output=True,check=check)
def event(name,**kw):
 row={'event':name,'time_ns':time.time_ns(),'mono_ns':time.monotonic_ns(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),**kw}
 with (R/'transitions.jsonl').open('a') as f:f.write(json.dumps(row)+'\n')
 cmd('logger','-t','hw2-transition',json.dumps(row));print(json.dumps(row))
def profile(p):
 cmd('systemctl','stop',unit)
 modes=[0o644,0o777,0o755] if p=='A' else [0o640,0o770,0o750]
 for path,mode in zip(['/etc/hw2/secret','/var/lib/hw2/spool','/usr/local/bin/hw2-operation'],modes):os.chmod(path,mode)
 drop=Path('/etc/systemd/system/hw2-control.service.d/profile.conf');drop.parent.mkdir(parents=True,exist_ok=True)
 drop.write_text('[Service]\nUser='+('root' if p=='A' else 'hw2svc')+'\nNoNewPrivileges='+('no' if p=='A' else 'yes')+'\nPrivateTmp='+('no' if p=='A' else 'yes')+'\nProtectSystem='+('no' if p=='A' else 'strict')+'\nReadWritePaths=/var/lib/hw2\n')
 Path('/etc/hw2/profile').write_text(p+'\n')
 # Remove host marker and /etc probe so the next result comes from the current process.
 for path in ['/tmp/hw2-private-marker','/etc/hw2-runtime-probe','/var/lib/hw2/runtime.json']:
  Path(path).unlink(missing_ok=True)
 cmd('systemctl','daemon-reload');cmd('systemctl','restart',unit);time.sleep(1.3)
def usertest(user,*args):
 r=cmd('runuser','-u',user,'--',*args,check=False);return {'rc':r.returncode,'stdout':r.stdout.strip(),'stderr':r.stderr.strip()}
def measure(label):
 props={}
 for k in ['User','NoNewPrivileges','PrivateTmp','ProtectSystem','MainPID','ActiveState']:
  props[k]=cmd('systemctl','show',unit,'-p',k,'--value').stdout.strip()
 modes={p:oct(stat.S_IMODE(Path(p).stat().st_mode)) for p in ['/etc/hw2/secret','/var/lib/hw2/spool','/usr/local/bin/hw2-operation']}
 # Actual access checks, rather than inferred mode-bit results.
 tests={u:{'secret':usertest(u,'cat','/etc/hw2/secret'),'spool':usertest(u,'touch','/var/lib/hw2/spool/probe-'+u),'tool':usertest(u,'/usr/local/bin/hw2-operation')} for u in ['hw2_reader','hw2_outsider']}
 runtime=json.loads(Path('/var/lib/hw2/runtime.json').read_text());hostmarker=Path('/tmp/hw2-private-marker').exists()
 unit_file=dict(line.split('=',1) for line in Path('/etc/systemd/system/hw2-control.service.d/profile.conf').read_text().splitlines() if '=' in line)
 d={'unit_file':unit_file,'label':label,'time_ns':time.time_ns(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'modes':modes,'properties':props,'access':tests,'runtime':runtime,'host_marker_visible':hostmarker,'profile_file':Path('/etc/hw2/profile').read_text().strip(),'package':cmd('rpm','-q','curl').stdout.strip()}
 if label in ['baseline-A','baseline-B']:
  dest=R/'profiles'/label[-1];dest.mkdir(parents=True,exist_ok=True)
  for source in ['/etc/systemd/system/hw2-control.service.d/profile.conf','/etc/hw2/profile']:
   (dest/Path(source).name).write_bytes(Path(source).read_bytes())
  (dest/'modes.json').write_text(json.dumps(modes))
 (R/(label+'.json')).write_text(json.dumps(d,indent=2));event('MEASURE',label=label,profile=d['profile_file']);return d
def assert_b(d):
 assert list(d['modes'].values())==['0o640','0o770','0o750']
 assert [d['properties'][k] for k in ['User','NoNewPrivileges','PrivateTmp','ProtectSystem']]==['hw2svc','yes','yes','strict']
 assert all(t['rc']!=0 for t in d['access']['hw2_outsider'].values())
 assert all(t['rc']==0 for t in d['access']['hw2_reader'].values())
 assert d['runtime']['pid']==int(d['properties']['MainPID']) and d['properties']['ActiveState']=='active'
 assert d['runtime']['uid']!=0 and d['runtime']['nnp']=='1' and not d['runtime']['etc_write'] and not d['host_marker_visible']
 print('PASS consistent protected profile, real access and service isolation')
action=sys.argv[1]
if action=='baseline':
 profile('A');a=measure('baseline-A');profile('B');b=measure('baseline-B');assert_b(b)
 Path('/var/lib/hw2/control-B.json').write_text(json.dumps({'expected_profile':'B','time_ns':time.time_ns(),'modes':b['modes'],'properties':b['properties']}))
 cmd('journalctl','--sync');(R/'journal-after-B.txt').write_text(cmd('journalctl','-t','hw2-transition','--no-pager').stdout)
 event('BASELINES_SAVED')
elif action=='rollback':
 before=Path('/var/lib/hw2/control-B.json').read_bytes()
 cmd('systemctl','stop',unit)
 archive=R/'profiles/A'
 for path,mode in json.loads((archive/'modes.json').read_text()).items():os.chmod(path,int(mode,8))
 Path('/etc/systemd/system/hw2-control.service.d/profile.conf').write_bytes((archive/'profile.conf').read_bytes())
 Path('/etc/hw2/profile').write_bytes((archive/'profile').read_bytes())
 for path in ['/tmp/hw2-private-marker','/etc/hw2-runtime-probe','/var/lib/hw2/runtime.json']:Path(path).unlink(missing_ok=True)
 cmd('systemctl','daemon-reload');cmd('systemctl','restart',unit);time.sleep(1.3)
 assert Path('/var/lib/hw2/control-B.json').read_bytes()==before
 event('PARTIAL_ROLLBACK',restored='file policies A',retained='control-B and previous journals')
 measure('rollback-before-reboot')
elif action=='detect':
 d=measure('rollback-after-reboot');b=json.loads((R/'baseline-B.json').read_text());a=json.loads((R/'baseline-A.json').read_text());matrix=[]
 for p in d['modes']:matrix.append({'clue':p,'A':a['modes'][p],'B':b['modes'][p],'observed':d['modes'][p],'old_detected':d['modes'][p]==a['modes'][p]})
 for k in ['User','NoNewPrivileges','PrivateTmp','ProtectSystem']:matrix.append({'clue':k,'A':a['properties'][k],'B':b['properties'][k],'observed':d['properties'][k],'old_detected':d['properties'][k]==a['properties'][k]})
 journal=cmd('journalctl','-t','hw2-transition','--no-pager').stdout;(R/'journal-detection.txt').write_text(journal)
 missing=cmd('journalctl','-t','hw2-never-emitted','--no-pager').stdout
 result={'actual_old_clues':7,'detected':sum(x['old_detected'] for x in matrix),'matrix':matrix,'historical_B_retained':'baseline-B' in journal,'control_B_retained':json.loads(Path('/var/lib/hw2/control-B.json').read_text())['expected_profile']=='B','missing_event_query':missing}
 assert result['detected']==7 and result['historical_B_retained'] and result['control_B_retained']
 (R/'detection.json').write_text(json.dumps(result,indent=2));event('OLD_PROFILE_DETECTED',detected=7,total=7);print(json.dumps(result,indent=2))
elif action=='restore':
 t=time.monotonic_ns();event('REPAIR_BEGIN');profile('B');d=measure('restored-B');assert_b(d);elapsed=(time.monotonic_ns()-t)/1e9
 event('REPAIR_COMPLETE',seconds=elapsed);(R/'repair.json').write_text(json.dumps({'seconds':elapsed,'checks_passed':True}));print('REPAIR_SECONDS',elapsed)
elif action=='update':
 before=cmd('rpm','-q','curl').stdout.strip();event('UPDATE_BEGIN',package=before)
 installed=cmd('apt-get','-y','install','curl');(R/'os-update.txt').write_text(installed.stdout+installed.stderr);print(installed.stdout)
 after=cmd('rpm','-q','curl').stdout.strip();assert before!=after;event('PACKAGE_UPDATED',before=before,after=after)
 cmd('systemctl','daemon-reload');event('DAEMON_RELOADED');profile('B');event('PROFILE_B_REAPPLIED');d=measure('after-update');assert_b(d);event('UPDATE_CHECKS_PASSED')
elif action=='cold':
 d=measure('after-cold-start');assert_b(d);assert d['package']==json.loads((R/'after-update.json').read_text())['package'];event('COLD_START_CHECKS_PASSED')
else:raise ValueError(action)
''',0o700)
run('systemctl','daemon-reload');run('systemctl','enable','hw2-control')
run('python3',str(R/'control.py'),'baseline')
print('HW2 two measured profiles prepared')
