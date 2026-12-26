import json,sys,datetime,subprocess
from pathlib import Path
R=Path('/root/hw1');what=sys.argv[1]
if what in ['A','B']:
 d=json.loads((R/f'results-{what}.json').read_text());part=int(sys.argv[2]);print('SAVED REAL PTY TRIAL: policy',what,'part',part)
 for i,r in enumerate(d['checks'][(part-1)*7:part*7],1+(part-1)*7):
  print(f"{i:02d} {'PASS' if r['ok'] else 'FAIL'} {r['name']}")
  details={k:v for k,v in r.items() if k not in ['name','ok','time_ns','mono_ns','reason']}
  if details:print('  '+json.dumps(details))
elif what=='timeline':
 d=json.loads((R/f'results-{sys.argv[2]}.json').read_text());print('INCIDENT CHRONOLOGY policy',d['policy'])
 for key in ['refusal_wall_ns','first_work_wall_ns']:
  print(key,datetime.datetime.fromtimestamp(d[key]/1e9).astimezone().isoformat())
 print('recovery_seconds =',round(d['recovery_seconds'],3),' limit = 300')
 for r in d['checks']:
  if any(w in r['name'] for w in ['revoked','current leader','attribution','background']):print('PASS' if r['ok'] else 'FAIL',r['name'],{k:v for k,v in r.items() if k not in ['name','ok','time_ns','mono_ns']})
elif what=='audit':
 rows=[json.loads(l) for l in Path('/var/log/hw1-audit.jsonl').read_text().splitlines()]
 for r in [r for r in rows if r['event'] in ['WORK','UNLOCK']][-8:]:
  print(datetime.datetime.fromtimestamp(r['time_ns']/1e9).astimezone().isoformat(),r['event'],r.get('actor'),r.get('target',''),{k:r[k] for k in ['uid','loginuid','policy'] if k in r})
elif what=='reboot':
 d=json.loads((R/f'reboot-{sys.argv[2]}.json').read_text());print('SAVED POST-REBOOT CHECKS',sys.argv[2]);print('boot_id',d['boot_id'])
 if 'checks' in d:
  for r in d['checks']:print('PASS' if r['ok'] else 'FAIL',r['name'])
 else:
  print(json.dumps(d,indent=2))
