from pathlib import Path
import sys
base=Path('/root/hw1/reboot.py').read_text()
prefix=base.split("s=json.loads(Path('/etc/hw1/state.json').read_text())\nrecord(")[0]
assert 'class Session' in prefix and 'policy B and shift persisted' not in prefix
exec(prefix.replace("R/f'reboot-transcript-{POLICY}.txt'", "R/f'review/postboot-transcript-{POLICY}.txt'"))
s=json.loads(Path('/etc/hw1/state.json').read_text())
record('policy A and shift B persisted',s['policy']=='A' and s['current_shift']=='B' and s['disabled']==['hw1_op_old'])
record('services auto started',sh('systemctl','is-active','hw1-background','hw1-sshd').stdout.split()==['active','active'])
for channel in ['console','ssh']:
    old=Session('hw1_op_old',channel,expect_success=False);record('administrative refusal after reboot '+channel,not old.good)
    good=Session('hw1_op_new',channel);rc,a=work(good);record('normal replacement work after reboot '+channel,rc==0)
head=Session('hw1_head_b','ssh',key=True)
rc,a=unlock(head,'hw1_op_old');record('cannot administratively enable after reboot',rc!=0)
rc,a=unlock(head,'hw1_op_new');record('cannot reset operator without failures',rc!=0)
(R/'review/postboot-A.json').write_text(json.dumps({'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'checks':results},indent=2))
for session in sessions:session.close()
LOG.close()
print('ALL SUPPLEMENTARY POST-BOOT A CHECKS PASSED')
