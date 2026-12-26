import json,sys,datetime,hashlib
from pathlib import Path
R=Path('/root/hw2');label=sys.argv[1]
def ts(ns):return datetime.datetime.fromtimestamp(ns/1e9).astimezone().isoformat(timespec='milliseconds')
if label in ['baseline-A','baseline-B','rollback-before-reboot','rollback-after-reboot','restored-B','after-update','after-cold-start']:
 d=json.loads((R/(label+'.json')).read_text());print('SAVED MEASUREMENT',label,ts(d['time_ns']));print('boot_id',d['boot_id'])
 if sys.argv[2]=='files':
  for p,v in d['modes'].items():print(p,v)
  for k in ['User','NoNewPrivileges','PrivateTmp','ProtectSystem']:print('FILE',k,d['unit_file'][k],'| LOADED',d['properties'][k])
  print('profile marker',d['profile_file'],'OS package',d['package'])
 elif sys.argv[2]=='access':
  for u,tests in d['access'].items():
   for name,result in tests.items():print(u,name,'rc='+str(result['rc']),result['stdout'] or result['stderr'])
  print('SERVICE',d['runtime']);print('host /tmp marker visible:',d['host_marker_visible']);print('service active:',d['properties']['ActiveState'])
elif label=='detect':
 d=json.loads((R/'detection.json').read_text());print('DETECTION AFTER REAL REBOOT')
 for row in d['matrix']:print(row['clue'],'A='+row['A'],'B='+row['B'],'observed='+row['observed'],'old='+str(row['old_detected']))
 print('Coverage',d['detected'],'/',d['actual_old_clues'],'=',d['detected']/d['actual_old_clues']*100,'%')
 print('Historical B journal retained:',d['historical_B_retained']);print('Local B control retained:',d['control_B_retained']);print('Unemitted event query:',repr(d['missing_event_query']))
elif label=='transitions':
 rows=[json.loads(l) for l in (R/'transitions.jsonl').read_text().splitlines()]
 for row in rows[-18:]:print(ts(row['time_ns']),row['event'],{k:v for k,v in row.items() if k not in ['time_ns','mono_ns','boot_id','event']})
elif label=='repair':print('MEASURED REPAIR',json.loads((R/'repair.json').read_text()))
elif label=='archive':
 for p in sorted((R/'profiles').rglob('*')):
  if p.is_file():print(p.relative_to(R),hashlib.sha256(p.read_bytes()).hexdigest())
