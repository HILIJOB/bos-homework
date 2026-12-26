import json,secrets,string,subprocess,os,time
from pathlib import Path
r=Path('/root/hw1'); data=json.loads((r/'secrets.json').read_text()); status=[]
for u in data:
    before=subprocess.run(['chage','-l',u],text=True,capture_output=True,check=True).stdout
    p=''.join(secrets.choice(string.ascii_letters+string.digits+'!@#%&') for _ in range(28))+'aA1!'
    subprocess.run(['chpasswd'],input=u+':'+p+'\n',text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    data[u]=p
    after=subprocess.run(['chage','-l',u],text=True,capture_output=True,check=True).stdout
    status.append({'user':u,'before':before,'after':after,'time_ns':time.time_ns()})
(r/'secrets.json').write_text(json.dumps(data));os.chmod(r/'secrets.json',0o600)
(r/'review/password-rotation.json').write_text(json.dumps(status,indent=2));print('Rotated test passwords:',len(status))
