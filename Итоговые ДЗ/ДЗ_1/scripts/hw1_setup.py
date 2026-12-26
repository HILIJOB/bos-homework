from pathlib import Path
import os,subprocess,json,secrets,shutil,pwd

R=Path('/root/hw1');R.mkdir(mode=0o700,exist_ok=True)
def run(*a,**kw):return subprocess.run(a,check=True,text=True,**kw)
def put(path,data,mode=0o644):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(data);p.chmod(mode)
for group in ['hw1-people','hw1-operators','hw1-heads','hw1-resource']:
 if subprocess.run(['getent','group',group],stdout=subprocess.DEVNULL).returncode:run('groupadd',group)
users=['hw1_head_a','hw1_head_b','hw1_op_old','hw1_op_new','hw1_op_move']
passwords={}
for u in users:
 try:pwd.getpwnam(u)
 except KeyError:run('useradd','-m','-s','/bin/bash','-G','hw1-people,'+('hw1-heads' if 'head' in u else 'hw1-operators'),u)
 passwords[u]=secrets.token_urlsafe(20)+'!aA1'
run('chpasswd',input=''.join(u+':'+p+'\n' for u,p in passwords.items()))
put(R/'secrets.json',json.dumps(passwords),0o600)
try:pwd.getpwnam('hw1_svc')
except KeyError:run('useradd','-r','-M','-g','hw1-resource','-s','/sbin/nologin','hw1_svc')
for p in ['/var/lib/hw1','/var/lib/hw1/faillock','/etc/hw1','/var/log/journal']:Path(p).mkdir(parents=True,exist_ok=True)
os.chown('/var/lib/hw1',0, __import__('grp').getgrnam('hw1-resource').gr_gid);os.chmod('/var/lib/hw1',0o2770)
put('/var/lib/hw1/shared.jsonl','',0o660);os.chown('/var/lib/hw1/shared.jsonl',0,__import__('grp').getgrnam('hw1-resource').gr_gid)
os.chmod('/var/lib/hw1/faillock',0o755)
for kind in ['login','sshd']:
 src=Path('/etc/pam.d')/kind;shutil.copy2(src,R/(kind+'.original'))
 lines=src.read_text().splitlines();auth=[l for l in lines if l.split() and l.split()[0]=='auth'];rest=[l for l in lines if not(l.split() and l.split()[0]=='auth')]
 put('/etc/pam.d/hw1-original-'+kind+'-auth','\n'.join(auth)+'\n')
 wrapper='''#%PAM-1.0
auth [success=1 default=ignore] pam_succeed_if.so user notingroup hw1-people
auth substack hw1-auth
auth [success=1 default=ignore] pam_succeed_if.so user ingroup hw1-people
auth substack hw1-original-KIND-auth
'''.replace('KIND',kind)
 if kind=='sshd':wrapper=wrapper.replace('#%PAM-1.0\n','#%PAM-1.0\nauth required pam_userpass.so\n')
 put(src,wrapper+'\n'.join(rest)+'\n')
put('/etc/pam.d/hw1-auth','''#%PAM-1.0
auth required pam_faillock.so preauth silent conf=/etc/security/hw1-faillock.conf
auth [success=1 default=bad] pam_tcb.so shadow fork try_first_pass
auth [default=die] pam_faillock.so authfail conf=/etc/security/hw1-faillock.conf
auth sufficient pam_faillock.so authsucc conf=/etc/security/hw1-faillock.conf
auth required pam_deny.so
''')
put('/usr/local/libexec/hw1-control',r'''#!/usr/bin/python3
import warnings
warnings.filterwarnings("ignore",category=DeprecationWarning)
import os,sys,json,pwd,spwd,time,re,subprocess,fcntl,calendar
from pathlib import Path
def emit(event,**kw):
 row={'time_ns':time.time_ns(),'mono_ns':time.monotonic_ns(),'event':event,**kw}
 with open('/var/log/hw1-audit.jsonl','a') as f:fcntl.flock(f,fcntl.LOCK_EX);f.write(json.dumps(row)+'\n')
 print(json.dumps(row),flush=True)
def deny(reason):emit('DENY',actor=actor,action=action,target=target,reason=reason);sys.exit(1)
if os.geteuid()!=0:sys.exit('Use the permitted sudo command')
actor=os.environ.get('SUDO_USER','');uid=os.environ.get('SUDO_UID','');action=sys.argv[1] if len(sys.argv)>1 else '';target=sys.argv[2] if len(sys.argv)>2 else actor
if not actor or str(pwd.getpwnam(actor).pw_uid)!=uid:sys.exit('Invalid sudo identity')
s=json.loads(Path('/etc/hw1/state.json').read_text());heads=s['heads'];ops=s['operators'];policy=s['policy']
def admin_disabled(u):
 shadow=spwd.getspnam(u)
 return u in s['disabled'] or shadow.sp_pwdp.startswith(('!','*')) or (shadow.sp_expire>=0 and shadow.sp_expire<=int(time.time()//86400))
def lock_active(u):
 config={}
 for line in Path('/etc/security/hw1-faillock.conf').read_text().splitlines():
  if '=' in line:
   key,value=line.split('=',1);config[key.strip()]=value.strip()
 threshold=int(config['deny']);interval=int(config['fail_interval']);duration=int(config['unlock_time'])
 if threshold!=s['deny'] or threshold<1 or interval<1 or duration<0:
  raise RuntimeError('inconsistent lock policy')
 env={**os.environ,'LC_ALL':'C','TZ':'UTC'}
 r=subprocess.run(['/sbin/faillock','--dir',config['dir'],'--user',u],capture_output=True,text=True,check=True,env=env)
 times=[]
 for line in r.stdout.splitlines():
  if re.search(r'\bV\s*$',line):
   stamp=line[:19]
   times.append(calendar.timegm(time.strptime(stamp,'%Y-%m-%d %H:%M:%S')))
 if not times:return False
 latest=max(times)
 if sum(latest-t<interval for t in times)<threshold:return False
 return duration==0 or int(time.time())<latest+duration
if action=='unlock':
 if len(sys.argv)!=3 or actor not in heads:deny('not a shift leader')
 if target not in ops:deny('target is not an operator')
 if heads[actor]!=s['current_shift'] or ops[target]!=heads[actor]:deny('outside current shift')
 if admin_disabled(target):deny('administratively disabled')
 if not lock_active(target):deny('not temporarily locked')
 subprocess.run(['/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',target,'--reset'],check=True)
 emit('UNLOCK',actor=actor,target=target,shift=s['current_shift'],policy=policy)
elif action=='work':
 if len(sys.argv)!=2 or actor not in ops:deny('not an operator')
 if admin_disabled(actor):deny('administratively disabled')
 if ops[actor]!=s['current_shift']:deny('outside current shift')
 if policy=='B' and lock_active(actor):deny('temporarily locked active session')
 row={'event':'WORK','actor':actor,'uid':int(uid),'loginuid':Path('/proc/self/loginuid').read_text().strip(),'time_ns':time.time_ns(),'mono_ns':time.monotonic_ns(),'policy':policy}
 with open('/var/lib/hw1/shared.jsonl','a') as f:fcntl.flock(f,fcntl.LOCK_EX);f.write(json.dumps(row)+'\n')
 emit('WORK',**{k:v for k,v in row.items() if k!='event'})
else:deny('unsupported action')
''',0o755)
put('/usr/local/libexec/hw1-background','''#!/usr/bin/python3
import time,os,json,fcntl
while True:
 with open('/var/lib/hw1/shared.jsonl','a') as f:
  fcntl.flock(f,fcntl.LOCK_EX);f.write(json.dumps({'event':'HEARTBEAT','actor':'hw1_svc','uid':os.getuid(),'time_ns':time.time_ns(),'mono_ns':time.monotonic_ns()})+'\\n')
 time.sleep(1)
''',0o755)
put('/etc/sudoers.d/hw1','''Defaults:hw1_head_a,hw1_head_b,hw1_op_old,hw1_op_new,hw1_op_move timestamp_timeout=0
%hw1-heads ALL=(root) NOPASSWD: /usr/local/libexec/hw1-control unlock *
%hw1-operators ALL=(root) NOPASSWD: /usr/local/libexec/hw1-control work
''',0o440)
run('visudo','-cf','/etc/sudoers.d/hw1')
put('/etc/openssh/hw1_sshd_config','''Port 2241
ListenAddress 127.0.0.1
PidFile /run/hw1-sshd.pid
HostKey /etc/openssh/ssh_host_ed25519_key
UsePAM yes
PasswordAuthentication yes
KbdInteractiveAuthentication no
PubkeyAuthentication yes
PermitRootLogin no
AllowUsers hw1_head_a hw1_head_b hw1_op_old hw1_op_new hw1_op_move
LogLevel VERBOSE
StrictModes yes
Match Group hw1-operators
 PubkeyAuthentication no
''')
run('/usr/sbin/sshd','-t','-f','/etc/openssh/hw1_sshd_config')
put('/etc/systemd/system/hw1-sshd.service','''[Unit]
Description=Homework 001-A loopback SSH channel
After=network.target
[Service]
ExecStart=/usr/sbin/sshd -D -f /etc/openssh/hw1_sshd_config -E /var/log/hw1-sshd.log
Restart=on-failure
[Install]
WantedBy=multi-user.target
''')
put('/etc/systemd/system/hw1-background.service','''[Unit]
Description=Homework shared resource background operation
[Service]
User=hw1_svc
Group=hw1-resource
ExecStart=/usr/local/libexec/hw1-background
NoNewPrivileges=yes
Restart=always
[Install]
WantedBy=multi-user.target
''')
(R/'keys').mkdir(mode=0o700,exist_ok=True)
for u in users[:2]:
 key=R/'keys'/u;run('ssh-keygen','-q','-t','ed25519','-N','','-f',str(key))
 home=Path(pwd.getpwnam(u).pw_dir);(home/'.ssh').mkdir(mode=0o700,exist_ok=True);put(home/'.ssh/authorized_keys',key.with_suffix('.pub').read_text(),0o600)
 run('chown','-R',u+':'+u,str(home/'.ssh'))
put(R/'admin.py','''#!/usr/bin/python3
import sys,json,subprocess,os,time
from pathlib import Path
policy=sys.argv[1];assert policy in ['A','B']
state={'policy':policy,'deny':5 if policy=='A' else 3,'current_shift':'A','heads':{'hw1_head_a':'A','hw1_head_b':'B'},'operators':{'hw1_op_old':'A','hw1_op_new':'B','hw1_op_move':'A'},'disabled':[]}
Path('/etc/hw1/state.json').write_text(json.dumps(state,indent=2));os.chmod('/etc/hw1/state.json',0o644)
Path('/etc/security/hw1-faillock.conf').write_text('dir = /var/lib/hw1/faillock\\ndeny = '+str(state['deny'])+'\\nfail_interval = 300\\nunlock_time = '+('30' if policy=='A' else '0')+'\\naudit\\n')
Path('/etc/passwdqc.conf').write_text('min=disabled,disabled,disabled,'+('14,14' if policy=='A' else '20,20')+'\\nmax=72\\npassphrase=3\\nmatch=4\\nsimilar=deny\\nrandom=47\\nenforce=everyone\\nretry=3\\n')
for u in list(state['heads'])+list(state['operators']):
 subprocess.run(['chage','-E','-1','-m','1','-M','90' if policy=='A' else '30','-W','7',u],check=True)
 subprocess.run(['/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u,'--reset'],check=True)
print(json.dumps(state))
''',0o700)
run('python3',str(R/'admin.py'),'A')
run('systemctl','daemon-reload');run('systemctl','enable','--now','hw1-background','hw1-sshd')
print('HW1 configuration deployed; management PAM branch preserved')
