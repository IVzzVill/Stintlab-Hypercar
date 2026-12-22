"""One-at-a-time sensitivity, common seeds, provisional zone geometry."""
import csv, math, os, sys
from pathlib import Path
import numpy as np
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import src.engine.simulator as sim
from src.engine.models import RaceConfig, Strategy
from scripts.compare_historical_2025 import historical_calendar

# Deliberately broad scenarios within the ordering of published landmarks;
# they are not confidence intervals or official position measurements.
RANGES = {'Z4': (1, 400., 1400.), 'Z12': (3, 3900., 5200.), 'A7-1': (4, 5300., 7300.), 'A8-1': (5, 7900., 9500.), 'SCLB': (6, 9700., 11200.)}
SEEDS = (42, 43, 44)

def scenarios(baseline):
    yield 'baseline', 'baseline', baseline
    for name,(index,low,high) in RANGES.items():
        for label,position in [('low',low),('high',high)]:
            values=list(baseline); values[index]=position
            if not all(a<b for a,b in zip(values,values[1:])): raise ValueError(f'invalid geometry {name}')
            yield name,label,tuple(values)

def main():
    base=sim.TRACK_EDGES_M
    calendar=historical_calendar(root/'data'/'lemans_2025_neutralizations_replay.csv')
    with (root/'data'/'lemans_2025_83_all_laps.csv').open(encoding='utf8',newline='') as f: real=list(csv.DictReader(f))
    out=[]
    try:
        for boundary,label,edges in scenarios(base):
            sim.TRACK_EDGES_M=edges
            for seed in SEEDS:
                config=RaceConfig(n_simulations=1,seed=seed,energy_per_green_lap_mj=float(os.environ.get('STINTLAB_SENSITIVITY_ENERGY_MJ','68')))
                seq=np.random.SeedSequence(seed).spawn(1)[0]
                _,traffic_seed,car_seed,_=seq.spawn(4)
                n=math.ceil((config.duration_hours*3600+5000)/config.traffic_interval_s)+1
                noise=np.random.default_rng(traffic_seed).exponential(1,size=n)
                car=sim._race(config,Strategy(),calendar,car_seed,noise)
                result=sim._finish(car,config.duration_hours*3600)
                pairs=min(370,len(result['trace']),len(real))
                if pairs != 370: raise RuntimeError('Expected at least 370 comparable laps')
                mae=float(np.mean([abs(result['trace'][i]['lap_time_s']-float(real[i]['lap_time_s'])) for i in range(pairs)]))
                out.append({'boundary':boundary,'scenario':label,'position_m': edges[RANGES[boundary][0]] if boundary in RANGES else '', 'seed':seed, 'laps':result['laps'],'pits':len(result['pits']),'mae_first_370_s':round(mae,3),'paired_laps':pairs})
    finally:
        sim.TRACK_EDGES_M=base
    path=root/'data'/'slow_zone_sensitivity_2025.csv'
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=out[0]); w.writeheader(); w.writerows(out)
    for boundary,label,_ in scenarios(base):
        rows=[r for r in out if r['boundary']==boundary and r['scenario']==label]
        print(boundary,label,'laps',','.join(str(r['laps']) for r in rows),'pits',','.join(str(r['pits']) for r in rows),'MAE 370',','.join(str(r['mae_first_370_s']) for r in rows))
    print('CSV:',path)
if __name__=='__main__': main()
