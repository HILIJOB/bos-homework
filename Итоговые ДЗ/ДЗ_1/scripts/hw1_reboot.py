import sys,glob,os,json,time,pwd,re,subprocess,signal
from pathlib import Path
sys.path[:0]=glob.glob('/root/hw1/*.whl')
import pexpect
R=Path('/root/hw1');POLICY=sys.argv[1];assert POLICY in ['A','B']
secrets=json.loads((R/'secrets.json').read_text());results=[];sessions=[]
LOG=open(R/f'reboot-transcript-{POLICY}.txt','w');os.chmod(R/f'reboot-transcript-{POLICY}.txt',0o600)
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
s=json.loads(Path('/etc/hw1/state.json').read_text())
record('policy B and shift persisted',s['policy']=='B' and s['current_shift']=='B' and s['disabled']==['hw1_op_old'])
record('manual temporary lock persisted across reboot',fails('hw1_op_move')>=3,failed_records=fails('hw1_op_move'))
for channel in ['console','ssh']:
 bad=Session('hw1_op_old',channel,expect_success=False);record('administrative refusal after reboot '+channel,not bad.good)
 blocked=Session('hw1_op_move',channel,expect_success=False);record('temporary refusal after reboot '+channel,not blocked.good)
 good=Session('hw1_op_new',channel);rc,a=work(good);record('normal replacement work after reboot '+channel,rc==0)
head=Session('hw1_head_b','ssh',key=True);rc,a=unlock(head,'hw1_op_move');record('delegated recovery after reboot',rc==0 and fails('hw1_op_move')==0)
rc,a=unlock(head,'hw1_op_old');record('cannot administratively enable after reboot',rc!=0)
record('services auto started',sh('systemctl','is-active','hw1-background','hw1-sshd').stdout.split()==['active','active'])
(R/'reboot-B.json').write_text(json.dumps({'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'checks':results},indent=2))
for session in sessions:session.close()
LOG.close()
print('ALL REBOOT CHECKS PASSED')
