from pathlib import Path
import json, sys, datetime
r=Path('/root/hw1/review')
which=sys.argv[1]
if which=='postboot':
    d=json.loads((r/'postboot-A.json').read_text())
    print('SAVED SUPPLEMENTARY POST-BOOT TEST - A')
    print('before boot_id:',(r/'before-A-boot-id').read_text().strip())
    print('after boot_id: ',d['boot_id'])
    for x in d['checks']: print('PASS' if x['ok'] else 'FAIL',x['name'])
    print(f"Checks: {sum(x['ok'] for x in d['checks'])}/{len(d['checks'])}")
elif which=='password':
    rows=json.loads((r/'password-policy.json').read_text())
    print('SAVED PASSWORD-POLICY TEST - privileged chpasswd')
    print('Policy | Length | Return code | Shadow hash changed')
    for x in rows: print(x['policy'],x['length'],x['returncode'],x['hash_changed'],sep=' | ')
    rows=json.loads((r/'password-policy-interactive.json').read_text())
    print('SAVED ORDINARY USER passwd TEST - PTY, four classes')
    print('Policy | Length | Return code | Shadow hash changed')
    for x in rows: print(x['policy'],x['length'],x['returncode'],x['hash_changed'],sep=' | ')
elif which=='repeat':
    for p in ['A','B']:
        d=json.loads((r/f'repeated-{p}.json').read_text())
        print(f"{p}: {sum(x['ok'] for x in d['checks'])}/{len(d['checks'])} checks, {d['recovery_seconds']:.3f} s to new console operation")
        print('Start:',datetime.datetime.fromtimestamp(d['refusal_wall_ns']/1e9).astimezone().isoformat())
        for x in d['checks']:
            if x['name'] in ['background work remained available','automatic recovery without leader','manual-only lock left for reboot persistence test']:
                print(x['name'],{k:v for k,v in x.items() if k not in ['name','ok','time_ns','mono_ns']})


elif which=='stale':
    print('SAVED TESTS - delegated reset of active and expired locks')
    for label in ['original','fixed-A','fixed-B']:
        d=json.loads((r/f'stale-{label}.json').read_text())
        print(label, 'active lock rc:',d[0]['returncode'])
        print('  after %.3f s; reset rc: %s'%(d[1]['elapsed_seconds'],d[1]['returncode']))
        print('  normal operation rc:',d[2]['returncode'])
        if label=='original': print('  OBSERVED DEFECT: expired A reset accepted')
        elif label=='fixed-A': print('  PASS: expired A reset denied')
        else: print('  PASS: manual B reset accepted')
elif which=='fixed':
    print('SAVED FULL REGRESSION - corrected lock-active helper')
    for policy in ['A','B']:
        d=json.loads((r/f'fixed-trial-{policy}.json').read_text())
        print(policy, sum(x['ok'] for x in d['checks']), '/',len(d['checks']), 'checks; recovery %.3f s'%d['recovery_seconds'])
        print('  Start:',datetime.datetime.fromtimestamp(d['refusal_wall_ns']/1e9).astimezone().isoformat())
        for x in d['checks']:
            if x['name']=='background work remained available':print('  Heartbeats:',x['heartbeat_count'],'max gap:',x['max_gap_seconds'],'s')
