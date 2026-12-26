import json, subprocess, secrets, string, time, pwd, spwd
from pathlib import Path
R=Path('/root/hw1/review')
user='hw1_audit_pwd'
if not any(x.pw_name==user for x in pwd.getpwall()): subprocess.run(['useradd','-M','-s','/bin/bash',user],check=True)
def candidate(n):
    while True:
        s=''.join(secrets.choice(string.ascii_letters+string.digits+'!@#%&') for _ in range(n))
        if all(any(y in group for y in s) for group in [string.ascii_lowercase,string.ascii_uppercase,string.digits,'!@#%&']): return s
rows=[]
for policy,lengths in [('A',[13,14,20]),('B',[19,20,24])]:
    subprocess.run(['python3','/root/hw1/admin.py',policy],check=True,stdout=subprocess.DEVNULL)
    for n in lengths:
        p=candidate(n); before=spwd.getspnam(user).sp_pwdp
        r=subprocess.run(['chpasswd'],input=user+':'+p+'\n',text=True,capture_output=True)
        changed=spwd.getspnam(user).sp_pwdp!=before
        row={'policy':policy,'length':n,'returncode':r.returncode,'hash_changed':changed,'time_ns':time.time_ns()}
        rows.append(row); print(json.dumps(row),flush=True)
(R/'password-policy.json').write_text(json.dumps(rows,indent=2))
