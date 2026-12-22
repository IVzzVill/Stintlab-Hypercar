"""Derive race-control intervals from replay messages; preserve message timestamps."""
import csv
from datetime import datetime
from pathlib import Path
root=Path(__file__).resolve().parents[1]
rows=list(csv.DictReader((root/'data/lemans_2025_race_control_replay.csv').open(encoding='utf-8',newline='')))
intervals=[]; active={}
for row in rows:
    msg=row['message'].upper(); kind=None; action=None
    if msg=='FULL COURSE YELLOW': kind,action='fcy','start'
    elif msg=='SAFETY CAR': kind,action='sc','start'
    elif msg=='GREEN FLAG':
        for k in ('fcy','sc'):
            if k in active: intervals.append((k,active.pop(k),row))
    elif msg.startswith('NEXT SLOW AT ') and ('SLOW AT ZONE ' in msg or 'SLOW AT ZONES ' in msg): kind,action='slow','start'
    elif msg.startswith('NEXT SLOW REMOVED') and ('SLOW ZONE REMOVED' in msg or 'SLOW ZONES REMOVED' in msg): kind,action='slow','end'
    if action=='start' and kind not in active: active[kind]=row
    elif action=='end' and kind in active: intervals.append((kind,active.pop(kind),row))
if active: raise ValueError(f'unclosed intervals: {list(active)}')
with (root/'data/lemans_2025_neutralizations_replay.csv').open('w',newline='',encoding='utf-8') as f:
    writer=csv.writer(f); writer.writerow(['kind','start_utc','end_utc','duration_s','start_message','end_message'])
    for kind,start,end in sorted(intervals,key=lambda x:x[1]['unix_ms']):
        writer.writerow([kind,start['timestamp_utc'],end['timestamp_utc'],(int(end['unix_ms'])-int(start['unix_ms']))/1000,start['message'],end['message']])
for kind in ('sc','fcy','slow'):
    subset=[(int(e['unix_ms'])-int(s['unix_ms']))/1000 for k,s,e in intervals if k==kind]
    print(kind, 'count',len(subset),'sum_s',round(sum(subset),3),'durations_s',[round(x,3) for x in subset])
