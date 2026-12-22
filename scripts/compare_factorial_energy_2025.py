"""Compare saved 68 and 72 MJ factorial runs using matched geometry and seed."""
import csv
from collections import Counter
from pathlib import Path
from statistics import mean, median
root=Path(__file__).resolve().parents[1]
def load(name):
    with (root/'data'/name).open(encoding='utf8',newline='') as f:
        return {(r['geometry'],int(r['seed'])):r for r in csv.DictReader(f)}
a=load('slow_zone_factorial_2025_72mj.csv');b=load('slow_zone_factorial_2025_68mj.csv')
if a.keys()!=b.keys(): raise ValueError('Seed/geometry keys do not match')
fields=('Z4_m','Z12_m','A7-1_m','A8-1_m','SCLB_m')
rows=[]
for key in sorted(a):
    x,y=a[key],b[key]
    if any(float(x[f])!=float(y[f]) for f in fields): raise ValueError('Geometry mismatch')
    rows.append({'geometry':key[0],'seed':key[1],'laps_72':int(x['laps']),'laps_68':int(y['laps']),'pits_72':int(x['pits']),'pits_68':int(y['pits']),'mae_72_s':float(x['mae_370_s']),'mae_68_s':float(y['mae_370_s']),'delta_laps_68_minus_72':int(y['laps'])-int(x['laps']),'delta_pits_68_minus_72':int(y['pits'])-int(x['pits']),'delta_mae_68_minus_72_s':round(float(y['mae_370_s'])-float(x['mae_370_s']),6)})
out=root/'data'/'slow_zone_factorial_energy_comparison.csv'
with out.open('w',encoding='utf8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
for group in ('baseline','factorial'):
    r=[x for x in rows if (x['geometry']=='baseline')==(group=='baseline')]
    print(group,'n',len(r),'laps72',dict(Counter(x['laps_72'] for x in r)),'laps68',dict(Counter(x['laps_68'] for x in r)))
    print('pits72',dict(Counter(x['pits_72'] for x in r)),'pits68',dict(Counter(x['pits_68'] for x in r)))
    print('MAE avg',round(mean(x['mae_72_s'] for x in r),3),round(mean(x['mae_68_s'] for x in r),3),'paired delta range',round(min(x['delta_mae_68_minus_72_s'] for x in r),3),round(max(x['delta_mae_68_minus_72_s'] for x in r),3))
print('CSV:',out)
