from pathlib import Path
import shutil
p=Path('/usr/local/libexec/hw1-control')
backup=Path('/root/hw1/review/hw1-control.original')
if not backup.exists(): shutil.copy2(p,backup)
s=backup.read_text()
s=s.replace('import os,sys,json,pwd,spwd,time,re,subprocess,fcntl','import os,sys,json,pwd,spwd,time,re,subprocess,fcntl,calendar')
old='''def failed(u):
 r=subprocess.run(['/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u],capture_output=True,text=True)
 return sum(bool(re.search(r'\\bV\\s*$',line)) for line in r.stdout.splitlines())
'''
new='''def lock_active(u):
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
  if re.search(r'\\bV\\s*$',line):
   stamp=line[:19]
   times.append(calendar.timegm(time.strptime(stamp,'%Y-%m-%d %H:%M:%S')))
 if not times:return False
 latest=max(times)
 if sum(latest-t<interval for t in times)<threshold:return False
 return duration==0 or int(time.time())<latest+duration
'''
assert old in s
s=s.replace(old,new).replace("if failed(target)<s['deny']:","if not lock_active(target):").replace("if policy=='B' and failed(actor)>=s['deny']:","if policy=='B' and lock_active(actor):")
compile(s,str(p),'exec')
tmp=p.with_suffix('.review');tmp.write_text(s);tmp.chmod(0o755);tmp.replace(p)
shutil.copy2(p,'/root/hw1/review/hw1-control.fixed')
print('Installed lock-active check in isolated review VM')
