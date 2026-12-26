from pathlib import Path
import json,subprocess,stat,pwd,time,hashlib
def cmd(*args):return subprocess.run(args,text=True,capture_output=True)
def check(name,ok):
 print(('PASS ' if ok else 'FAIL ')+name,flush=True)
 if not ok:raise SystemExit(1)
cases=[('/etc/hw2/secret',0o640,['cat','/etc/hw2/secret']),('/var/lib/hw2/spool',0o770,['touch','/var/lib/hw2/spool/minimal-check']),('/usr/local/bin/hw2-operation',0o750,['/usr/local/bin/hw2-operation'])]
for path,mode,args in cases:
 check(path+' mode + reader allow + outsider deny',stat.S_IMODE(Path(path).stat().st_mode)==mode and cmd('runuser','-u','hw2_reader','--',*args).returncode==0 and cmd('runuser','-u','hw2_outsider','--',*args).returncode!=0)
props={k:cmd('systemctl','show','hw2-control','-p',k,'--value').stdout.strip() for k in ['User','NoNewPrivileges','PrivateTmp','ProtectSystem','MainPID','ActiveState']}
runtime=json.loads(Path('/var/lib/hw2/runtime.json').read_text())
check('service active and runtime belongs to current PID',props['ActiveState']=='active' and int(props['MainPID'])==runtime['pid'] and 0<time.time_ns()-runtime['time_ns']<5e9)
check('User=hw2svc, real service UID',props['User']=='hw2svc' and runtime['uid']==pwd.getpwnam('hw2svc').pw_uid)
check('NoNewPrivileges=yes, process NoNewPrivs=1',props['NoNewPrivileges']=='yes' and runtime['nnp']=='1')
check('PrivateTmp=yes, service marker absent from host /tmp',props['PrivateTmp']=='yes' and not Path('/tmp/hw2-private-marker').exists())
check('ProtectSystem=strict, service cannot write /etc',props['ProtectSystem']=='strict' and not runtime['etc_write'])
profile=Path('/etc/systemd/system/hw2-control.service.d/profile.conf')
check('actual unit file equals archived protected profile',profile.read_bytes()==Path('/root/hw2/profiles/B/profile.conf').read_bytes())
print('MINIMAL POST-ROLLBACK CHECKS PASSED')
