from pathlib import Path
import sys
base=Path('/root/hw1/reboot.py').read_text()
prefix=base.split("s=json.loads(Path('/etc/hw1/state.json').read_text())\nrecord(")[0]
exec(prefix.replace("R/f'reboot-transcript-{POLICY}.txt'", "R/f'review/stale-transcript-{sys.argv[2]}.txt'"))
label=sys.argv[2]
sh('python3','/root/hw1/admin.py',POLICY);statechange(current_shift='B')
head=Session('hw1_head_b','ssh',key=True)
u='hw1_op_new'; n=lock(u);rc,out=unlock(head,u)
rows=[{'case':'live lock','count':n,'returncode':rc,'output':out,'time_ns':time.time_ns()}]
print('Live lock count:',n,'unlock rc:',rc,flush=True)
n=lock(u); t0=time.monotonic(); before=sh('/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u).stdout
print('Waiting for real configured timeout (31.5 s)',flush=True);time.sleep(31.5)
after=sh('/sbin/faillock','--dir','/var/lib/hw1/faillock','--user',u).stdout
if POLICY=='B':
 blocked=Session(u,'console',expect_success=False); print('B correct password refused before manual reset:',not blocked.good,flush=True)
rc,out=unlock(head,u);elapsed=time.monotonic()-t0
rows.append({'case':'after 31.5 s wait','count':n,'before':before,'after':after,'returncode':rc,'output':out,'elapsed_seconds':elapsed,'time_ns':time.time_ns()})
print('Lock check after',round(elapsed,3),'s, unlock rc:',rc,flush=True)
valid=Session(u,'console');rc2,a=work(valid)
rows.append({'case':'normal login after timeout','returncode':rc2,'time_ns':time.time_ns()}); print('Normal operation after timeout rc:',rc2,flush=True)
(R/f'review/stale-{label}.json').write_text(json.dumps(rows,indent=2));head.close();valid.close();LOG.close()

