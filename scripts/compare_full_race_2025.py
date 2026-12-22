"""Contraste descriptivo reproducible con el Ferrari 83 de Le Mans 2025."""
import csv
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import compare

path=Path(__file__).resolve().parents[1]/'data'/'lemans_2025_83_all_laps.csv'
with path.open(newline='',encoding='utf-8') as f:
    actual=list(csv.DictReader(f))
pits={int(x['lap']) for x in actual if x['pit_crossing']=='True'}
# Filtro de ritmo aproximado: no certifica bandera verde.
real=[float(x['lap_time_s']) for x in actual if int(x['lap'])>1 and int(x['lap']) not in pits and int(x['lap'])-1 not in pits and float(x['lap_time_s'])<230]
result=compare(RaceConfig(n_simulations=100,seed=42),Strategy(),Strategy(lift_fraction=.04))
index=result['representative']['scenario_index']
car=result['a'][index]
sim_pits={p['after_lap']+1 for p in car['pits']}
sim=[x['lap_time_s'] for x in result['representative']['a'] if x['lap']>1 and x['lap'] not in sim_pits and x['state']=='green' and x['lap_time_s']<230]
for name,values in [('real',real),('simulado',sim)]:
    print(f'{name}: n={len(values)}, mediana={np.median(values):.3f}s, media={np.mean(values):.3f}s, p10={np.percentile(values,10):.3f}s, p90={np.percentile(values,90):.3f}s')
print(f"escenario={index+1}, vueltas={car['laps']}, paradas={len(car['pits'])}; marcas B oficiales={len(pits)}")
