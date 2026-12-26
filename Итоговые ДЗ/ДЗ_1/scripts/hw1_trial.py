import sys,glob,os,json,time,pwd,re,subprocess,signal
from pathlib import Path
sys.path[:0]=glob.glob('/root/hw1/*.whl')
import pexpect
R=Path('/root/hw1');POLICY=sys.argv[1];assert POLICY in ['A','B']
subprocess.run(['python3',str(R/'admin.py'),POLICY],check=True,stdout=subprocess.DEVNULL)
secrets=json.loads((R/'secrets.json').read_text());results=[];sessions=[]
LOG=open(R/f'transcript-{POLICY}.txt','w');os.chmod(R/f'transcript-{POLICY}.txt',0o600)
PROMPT=r'[$#] '
def sh(*args,check=True):return subprocess.run(args,check=check,text=True,capture_output=True)
def record(name,ok,**detail):
 row={'name':name,'ok':bool(ok),'time_ns':time.time_ns(),'mono_ns':time.monotonic_ns(),**detail};results.append(row)
 print(('PASS ' if ok else 'FAIL ')+name+' '+json.dumps(detail,ensure_ascii=False),flush=True)
 if not ok:raise RuntimeError(name)
class Session:
 def __init__(self,u,channel='console',password=None,key=False,expect_success=True):
  self.user=u;self.channel=channel
  if channel=='console':cmd='/bin/login';args=[u]
  else:
   cmd='/usr/bin/ssh';args=['-tt','-p','2241','-o','StrictHostKeyChecking=no','-o','UserKnownHostsFile=/dev/null','-o','NumberOfPasswordPrompts=1','-o','ConnectTimeout=5']
   args+=['-i',str(R/'keys'/u),'-o','BatchMode=yes'] if key else ['-o','PubkeyAuthentication=no','-o','PreferredAuthentications=password']
   args+=[u+'@127.0.0.1']
  self.c=pexpect.spawn(cmd,args,encoding='utf-8',codec_errors='replace',timeout=15,env={**os.environ,'LANG':'C.UTF-8','LC_ALL':'C.UTF-8','TERM':'xterm'})
  self.c.logfile_read=LOG
  if not key:
   i=self.c.expect(['[Pp]assword:',pexpect.EOF,pexpect.TIMEOUT])
   if i==0:self.c.sendline(password if password is not None else secrets[u])
  i=self.c.expect([PROMPT,'Login incorrect','Permission denied','Authentication failure','Account locked','account has expired',pexpect.EOF,pexpect.TIMEOUT])
  self.good=i==0
  if expect_success and not self.good:raise RuntimeError(f'Login failed: {u} {channel}: '+self.c.before[-700:])
  if not self.good:self.close()
  else:sessions.append(self)
 def command(self,cmd):
  self.c.sendline(cmd+'; rc=$?; printf "\\n__HW1_RC__%s\\n" "$rc"')
  self.c.expect(r'__HW1_RC__(\d+)\r?\n');rc=int(self.c.match.group(1));out=self.c.before
  self.c.expect(PROMPT);return rc,out
 def close(self):
  if self.c.isalive():self.c.close(force=True)
def reset(u):sh('/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u,'--reset')
def fails(u):
 text=sh('/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u).stdout
 return sum(bool(re.search(r'\bV\s*$',x)) for x in text.splitlines())
def lock(u):
 reset(u)
 for i in range(5 if POLICY=='A' else 3):
  c=Session(u,'console' if i%2==0 else 'ssh',password='Definitely-Wrong-Password!',expect_success=False)
  if c.good:raise RuntimeError('Wrong password accepted')
 return fails(u)
def statechange(**kw):
 p=Path('/etc/hw1/state.json');s=json.loads(p.read_text());s.update(kw);p.write_text(json.dumps(s,indent=2));return s
def work(s):return s.command('sudo -n /usr/local/libexec/hw1-control work')
def unlock(s,u):return s.command('sudo -n /usr/local/libexec/hw1-control unlock '+u)
try:
 headA=Session('hw1_head_a','ssh',key=True);headB=Session('hw1_head_b','ssh',key=True)
 record('both leaders logged before transfer',True,head_a_pid=headA.c.pid,head_b_pid=headB.c.pid)
 old=Session('hw1_op_old');rc,out=work(old);record('old shift working before incident',rc==0)
 for group in ['hw1-shift-a','hw1-shift-b']:
  if sh('getent','group',group,check=False).returncode:sh('groupadd',group)
 sh('gpasswd','-d','hw1_op_move','hw1-shift-b',check=False)
 sh('usermod','-aG','hw1-shift-a','hw1_op_move')
 count=lock('hw1_op_move');record('transfer operator temporary lock',count>=(5 if POLICY=='A' else 3),failed_records=count)
 state=json.loads(Path('/etc/hw1/state.json').read_text());state['operators']['hw1_op_move']='B';statechange(operators=state['operators'])
 sh('gpasswd','-d','hw1_op_move','hw1-shift-a');sh('usermod','-aG','hw1-shift-b','hw1_op_move')
 rc,a=unlock(headA,'hw1_op_move');record('old leader denied after live transfer',rc!=0,reason=a[-350:])
 rc,a=unlock(headB,'hw1_op_move');record('new leader denied before shift activation',rc!=0)
 statechange(current_shift='B')
 rc,a=unlock(headB,'hw1_op_move');record('new leader unlocks without reconnect',rc==0,failed_records=fails('hw1_op_move'))
 sh('chage','-E','0','hw1_op_move');statechange(disabled=['hw1_op_move'])
 rc,a=unlock(headB,'hw1_op_move');record('own-shift administrative disable cannot be cleared',rc!=0 and 'administratively disabled' in a)
 sh('chage','-E','-1','hw1_op_move');statechange(disabled=[])
 rc,a=unlock(headB,'hw1_head_b');record('leader cannot unlock self',rc!=0)
 rc,a=headB.command('sudo -n /usr/bin/passwd hw1_op_new');record('leader cannot change operator password',rc!=0)
 rc,a=headB.command('sudo -n /bin/bash -c id');record('leader cannot acquire unrestricted root shell',rc!=0)
 new_active=Session('hw1_op_new','ssh');rc,a=work(new_active);record('replacement active SSH session before temporary lock',rc==0)
 bgpid=sh('systemctl','show','hw1-background','-p','MainPID','--value').stdout.strip()
 sh('chage','-E','0','hw1_op_old');statechange(disabled=['hw1_op_old'])
 if POLICY=='B':
  sh('loginctl','terminate-user','hw1_op_old',check=False);sh('pkill','-KILL','-u','hw1_op_old',check=False);time.sleep(.5)
 count=lock('hw1_op_new');record('replacement blocked by failures from both channels',count>=(5 if POLICY=='A' else 3),failed_records=count)
 t0=time.monotonic_ns();wall0=time.time_ns()
 for channel in ['console','ssh']:
  c=Session('hw1_op_new',channel,expect_success=False);record('valid password rejected during lock: '+channel,not c.good)
 if POLICY=='A':
  rc,a=old.command('id -un');alive=rc==0
  rc,a=work(old);record('revoked old session remains but work denied',alive and rc!=0 and ('administratively disabled' in a or 'Account expired' in a))
 else:
  time.sleep(.5);record('revoked old session terminated',sh('pgrep','-u','hw1_op_old',check=False).returncode!=0)
 rc,a=work(new_active);record('temporary lock handling for already open session',rc==(0 if POLICY=='A' else 1),policy=POLICY)
 rc,a=unlock(headA,'hw1_op_new');record('inactive shift leader denied recovery',rc!=0)
 rc,a=unlock(headB,'hw1_op_old');record('leader cannot restore departing operator',rc!=0)
 rc,a=unlock(headB,'hw1_op_new');record('current leader restores replacement',rc==0)
 console=Session('hw1_op_new');rc,a=work(console);t1=time.monotonic_ns();wall1=time.time_ns();recovery=(t1-t0)/1e9
 record('first normal operation of new shift',rc==0 and recovery<=300,recovery_seconds=round(recovery,3),actor='hw1_op_new',channel='console')
 remote=Session('hw1_op_new','ssh');rc,a=work(remote);record('new shift operation through SSH',rc==0)
 audit=[json.loads(l) for l in Path('/var/log/hw1-audit.jsonl').read_text().splitlines() if l.strip()]
 workrows=[r for r in audit if r['event']=='WORK' and r.get('actor')=='hw1_op_new' and wall0<=r['time_ns']<=time.time_ns()]
 unlockrows=[r for r in audit if r['event']=='UNLOCK' and r.get('target')=='hw1_op_new' and wall0<=r['time_ns']<=wall1]
 record('attribution: operator, loginuid and unlocking leader',len(workrows)>=2 and all(r['uid']==pwd.getpwnam('hw1_op_new').pw_uid and r['loginuid']==str(r['uid']) for r in workrows) and len(unlockrows)==1 and unlockrows[0]['actor']=='hw1_head_b')
 pid2=sh('systemctl','show','hw1-background','-p','MainPID','--value').stdout.strip();rows=[json.loads(l) for l in Path('/var/lib/hw1/shared.jsonl').read_text().splitlines() if l.strip()]
 beats=[r for r in rows if r['event']=='HEARTBEAT' and wall0<=r['time_ns']<=time.time_ns()]
 gaps=[(b['time_ns']-a['time_ns'])/1e9 for a,b in zip(beats,beats[1:])]
 record('background work remained available',bgpid==pid2 and len(beats)>=2,heartbeat_count=len(beats),max_gap_seconds=round(max(gaps,default=0),3),service_uid=pwd.getpwnam('hw1_svc').pw_uid)
 if POLICY=='A':
  count=lock('hw1_op_move');start=time.monotonic();time.sleep(31)
  auto=Session('hw1_op_move');rc,a=work(auto);record('automatic recovery without leader',rc==0,wait_seconds=round(time.monotonic()-start,3))
 else:
  count=lock('hw1_op_move');record('manual-only lock left for reboot persistence test',count>=3,failed_records=count)
 (R/f'results-{POLICY}.json').write_text(json.dumps({'policy':POLICY,'recovery_seconds':recovery,'refusal_wall_ns':wall0,'first_work_wall_ns':wall1,'checks':results},indent=2,ensure_ascii=False))
 print('ALL CHECKS PASSED: '+POLICY,flush=True)
finally:
 for s in sessions:
  try:s.close()
  except Exception:pass
 LOG.close()



