"""Paired factorial effects and second-order interactions from experiment CSV."""
import csv, itertools, statistics
from pathlib import Path
path=Path(__file__).resolve().parents[1]/'data'/'slow_zone_factorial_2025.csv'
with path.open(encoding='utf8',newline='') as f:
    rows=[r for r in csv.DictReader(f) if r['geometry']!='baseline']
lookup={(r['seed'],r['geometry']):float(r['mae_370_s']) for r in rows}
seeds=sorted({r['seed'] for r in rows},key=int)
names=('Z4','Z12','A7-1','A8-1','SCLB')
for i,j in itertools.combinations(range(5),2):
    values=[]
    for seed in seeds:
        for others in itertools.product('01',repeat=3):
            def label(a,b):
                it=iter(others)
                return ''.join(a if k==i else b if k==j else next(it) for k in range(5))
            values.append(lookup[(seed,label('1','1'))]-lookup[(seed,label('1','0'))]-lookup[(seed,label('0','1'))]+lookup[(seed,label('0','0'))])
    print(f'{names[i]} × {names[j]}: mean={statistics.mean(values):.4f}s, min={min(values):.4f}s, max={max(values):.4f}s')
