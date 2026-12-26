import json, subprocess, secrets, string, time, pwd, spwd, glob, sys, os
from pathlib import Path
sys.path[:0]=glob.glob('/root/hw1/*.whl')
import pexpect
R=Path('/root/hw1/review'); user='hw1_audit_pwd'
def candidate(n):
    while True:
        s=secrets.choice(string.ascii_lowercase)+''.join(secrets.choice(string.ascii_letters+string.digits+'!@#%&') for _ in range(n-2))+secrets.choice(string.ascii_lowercase)
        if all(any(y in group for y in s) for group in [string.ascii_lowercase,string.ascii_uppercase,string.digits,'!@#%&']): return s
rows=[]
for policy,lengths in [('A',[13,13,14,14,20]),('B',[19,19,20,20,24])]:
    subprocess.run(['python3','/root/hw1/admin.py',policy],check=True,stdout=subprocess.DEVNULL)
    for n in lengths:
        old=candidate(28); new=candidate(n)
        subprocess.run(['chpasswd'],input=user+':'+old+'\n',text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(['chage','-m','0',user],check=True)
        before=spwd.getspnam(user).sp_pwdp
        c=pexpect.spawn('/usr/sbin/runuser',['-u',user,'--','/usr/bin/passwd',user],encoding='utf-8',timeout=10,env={**os.environ,'LANG':'C','LC_ALL':'C'})
        try:
            i=c.expect(['Current password:','Enter new password:',pexpect.EOF,pexpect.TIMEOUT])
            if i==0: c.sendline(old); i=c.expect(['Enter new password:',pexpect.EOF,pexpect.TIMEOUT]); assert i==0
            elif i!=1: raise RuntimeError('initial password prompt missing')
            c.sendline(new)
            i=c.expect(['Re-type new password:', 'BAD PASSWORD', 'Enter new password:',pexpect.EOF,pexpect.TIMEOUT])
            if i==0:
                c.sendline(new); c.expect([pexpect.EOF,pexpect.TIMEOUT]); reason='confirmation prompt reached'
            elif i in [1,2]: reason='quality rejection or repeated prompt'; c.sendcontrol('c')
            elif i==3: reason='early exit'
            else: reason='timeout'; c.sendcontrol('c')
        finally: c.close(force=True)
        changed=spwd.getspnam(user).sp_pwdp!=before
        row={'policy':policy,'length':n,'returncode':c.exitstatus,'signal':c.signalstatus,'hash_changed':changed,'result':reason,'time_ns':time.time_ns()}
        rows.append(row); print(json.dumps(row),flush=True)
(R/'password-policy-interactive.json').write_text(json.dumps(rows,indent=2))





