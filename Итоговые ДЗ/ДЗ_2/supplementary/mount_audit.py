from pathlib import Path
import subprocess,os,json,time,stat,pwd,sys
r=Path('/root/hw2/review');r.mkdir(mode=0o700,exist_ok=True)
label=sys.argv[1]
def run(*args,check=True):return subprocess.run(args,text=True,capture_output=True,check=check)
unit='hw2-control.service'
props={k:run('systemctl','show',unit,'-p',k,'--value').stdout.strip() for k in ['MainPID','ActiveState','User','NoNewPrivileges','PrivateTmp','ProtectSystem']}
pid=int(props['MainPID']);assert props['ActiveState']=='active' and pid>0
ps={line.split(':',1)[0]:line.split(':',1)[1].strip() for line in Path(f'/proc/{pid}/status').read_text().splitlines() if ':' in line}
modes={p:oct(stat.S_IMODE(Path(p).stat().st_mode)) for p in ['/etc/hw2/secret','/var/lib/hw2/spool','/usr/local/bin/hw2-operation']}
mounts={p:run('findmnt','-N',str(pid),'-n','-T',p,'-o','TARGET,VFS-OPTIONS,FS-OPTIONS').stdout.strip() for p in ['/etc','/var/lib/hw2','/tmp']}
etc_ro='ro' in mounts['/etc'].split()[1].split(',')
spool_rw='rw' in mounts['/var/lib/hw2'].split()[1].split(',')
ns_marker=run('nsenter','-t',str(pid),'-m','--','test','-f','/tmp/hw2-private-marker',check=False).returncode==0
host_marker=Path('/tmp/hw2-private-marker').exists()
access={}
for role in ['hw2_reader','hw2_outsider']:
    unique=f'/var/lib/hw2/spool/review-{role}-{time.time_ns()}'
    access[role]={k:run('runuser','-u',role,'--',*cmd,check=False).returncode for k,cmd in {'secret':['cat','/etc/hw2/secret'],'spool':['touch',unique],'tool':['/usr/local/bin/hw2-operation']}.items()}
    Path(unique).unlink(missing_ok=True)
runtime=json.loads(Path('/var/lib/hw2/runtime.json').read_text())
uid=int(ps['Uid'].split()[0]);fresh=runtime['pid']==pid and 0<=time.time_ns()-runtime['time_ns']<5e9
assert fresh and ns_marker
independent={'secret access':access['hw2_outsider']['secret']==0,'spool access':access['hw2_outsider']['spool']==0,'tool access':access['hw2_outsider']['tool']==0,'service root UID':uid==0,'NoNewPrivs disabled':ps['NoNewPrivs']=='0','PrivateTmp disabled':host_marker and ns_marker,'ProtectSystem mount writable':not etc_ro}
result={'label':label,'time_ns':time.time_ns(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'properties':props,'modes':modes,'mounts':mounts,'etc_readonly_in_service_namespace':etc_ro,'data_rw_in_service_namespace':spool_rw,'uid':uid,'nnp':ps['NoNewPrivs'],'host_marker':host_marker,'service_marker':ns_marker,'runtime_fresh_pid':fresh,'access':access,'old_runtime_signals':independent,'old_count':sum(independent.values())}
(r/(label+'.json')).write_text(json.dumps(result,indent=2));print('MEASUREMENT',label,'boot_id',result['boot_id']);print('Current PID',pid,'UID',uid,'NoNewPrivs',ps['NoNewPrivs']);print('Mount /etc:',mounts['/etc']);print('Mount /var/lib/hw2:',mounts['/var/lib/hw2']);print('Mount /tmp:',mounts['/tmp']);print('Marker host / service:',host_marker,ns_marker);print('Reader return codes:',access['hw2_reader']);print('Outsider return codes:',access['hw2_outsider']);print('Old runtime signals:',result['old_count'],'/7');print('runtime fresh and PID matches:',fresh)
assert spool_rw and all(x==0 for x in access['hw2_reader'].values())
assert result['old_count']==(7 if label.startswith('A') else 0)
