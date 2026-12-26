import json,re
from pathlib import Path
p=next(Path('.').glob('audit_ДЗ1*'));q=Path('audit_vm/evidence_hw1')
for folder,label in [(p/'export','original'),(q,'repeated'),(q,'fixed-trial')]:
 for pol in ['A','B']:
  f=folder/(f'results-{pol}.json' if label=='original' else f'{label}-{pol}.json'); d=json.loads(f.read_text())
  t=(p/'configuration'/f'transcript-{pol}.txt' if label=='original' else q/(f'repeated-transcript-{pol}.txt' if label=='repeated' else f'fixed-trial-{pol}-transcript.txt')).read_text()
  ev=[]
  for line in t.splitlines():
   if '"event": "WORK"' in line and '"actor": "hw1_op_new"' in line:
    try: ev.append(json.loads(line[line.index('{'):line.rindex('}')+1]))
    except ValueError:pass
  later=[x for x in ev if x['time_ns']>=d['refusal_wall_ns']]
  last=next(x for x in d['checks'] if x['name']=='first normal operation of new shift'); first=next(x for x in d['checks'] if x['name']=='valid password rejected during lock: console')
  print(label,pol,'recovery',round(d['recovery_seconds'],3),'first work after t0',round((later[0]['time_ns']-d['refusal_wall_ns'])/1e9,3),'first confirmed denial to first work',round((later[0]['time_ns']-first['time_ns'])/1e9,3),'work event',later[0]['time_ns'])
