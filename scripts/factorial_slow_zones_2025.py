"""Full 2^5 factorial geometry experiment using paired random scenarios."""
import csv
import itertools
import math
import os
import sys
from pathlib import Path
import numpy as np
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import src.engine.simulator as sim
from src.engine.models import RaceConfig, Strategy
from scripts.compare_historical_2025 import historical_calendar
from scripts.sensitivity_slow_zones_2025 import RANGES

NAMES = tuple(RANGES)
SEEDS = tuple(range(42, 72))
FIXED_LAPS = 370

def geometries(base):
    """Return baseline plus all 32 low/high combinations in stable order."""
    yield 'baseline', base
    for bits in itertools.product((0, 1), repeat=len(NAMES)):
        edges = list(base)
        for name, bit in zip(NAMES, bits):
            index, low, high = RANGES[name]
            edges[index] = (low, high)[bit]
        if not all(a < b for a, b in zip(edges, edges[1:])):
            raise ValueError(f'Invalid combination: {bits}')
        yield ''.join(map(str, bits)), tuple(edges)

def run(seed, calendar, actual):
    config = RaceConfig(n_simulations=1, seed=seed, energy_per_green_lap_mj=float(os.environ.get('STINTLAB_SENSITIVITY_ENERGY_MJ','68')))
    seq = np.random.SeedSequence(seed).spawn(1)[0]
    _, traffic_seed, car_seed, _ = seq.spawn(4)
    n = math.ceil((config.duration_hours*3600+5000)/config.traffic_interval_s)+1
    noise = np.random.default_rng(traffic_seed).exponential(1, size=n)
    car = sim._race(config, Strategy(), calendar, car_seed, noise)
    result = sim._finish(car, config.duration_hours*3600)
    if len(result['trace']) < FIXED_LAPS or len(actual) < FIXED_LAPS:
        raise ValueError('Not enough matched laps')
    mae = float(np.mean([abs(result['trace'][i]['lap_time_s']-float(actual[i]['lap_time_s'])) for i in range(FIXED_LAPS)]))
    return result['laps'], len(result['pits']), mae

def main():
    base = sim.TRACK_EDGES_M
    calendar = historical_calendar(root/'data'/'lemans_2025_neutralizations_replay.csv')
    with (root/'data'/'lemans_2025_83_all_laps.csv').open(encoding='utf8',newline='') as f:
        actual = list(csv.DictReader(f))
    rows=[]
    try:
        for label, edges in geometries(base):
            sim.TRACK_EDGES_M = edges
            for seed in SEEDS:
                laps, pits, mae = run(seed, calendar, actual)
                row={'geometry':label, 'seed':seed, 'laps':laps, 'pits':pits, 'mae_370_s':round(mae,6), 'paired_laps':FIXED_LAPS}
                row.update({name+'_m':edges[RANGES[name][0]] for name in NAMES})
                rows.append(row)
    finally:
        sim.TRACK_EDGES_M = base
    baseline={r['seed']:r for r in rows if r['geometry']=='baseline'}
    for row in rows:
        b=baseline[row['seed']]
        row['delta_laps']=row['laps']-b['laps']
        row['delta_pits']=row['pits']-b['pits']
        row['delta_mae_s']=round(row['mae_370_s']-b['mae_370_s'],6)
    path=root/'data'/'slow_zone_factorial_2025.csv'
    with path.open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader(); w.writerows(rows)
    changed=[r for r in rows if r['geometry']!='baseline']
    print('runs',len(rows),'geometries',len(set(r['geometry'] for r in rows)),'seeds',len(SEEDS))
    for name in ('laps','pits','mae_370_s','delta_laps','delta_pits','delta_mae_s'):
        v=[r[name] for r in changed]; print(name,'min',min(v),'max',max(v),'median',round(float(np.median(v)),4))
    print('changed paired lap counts:',sum(r['delta_laps']!=0 for r in changed),'of',len(changed))
    print('changed paired pit counts:',sum(r['delta_pits']!=0 for r in changed),'of',len(changed))
    print('CSV:',path)

if __name__=='__main__': main()
