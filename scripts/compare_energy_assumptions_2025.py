"""Compare energy assumptions against the fixed historical pit markers."""
import csv,math,sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from src.engine.models import RaceConfig,Strategy
from src.engine.simulator import _race
from scripts.compare_historical_2025 import historical_calendar

def main():
    with (root/'data'/'lemans_2025_83_all_laps.csv').open(encoding='utf8',newline='') as f: rows=list(csv.DictReader(f))
    markers=frozenset(int(r['lap']) for r in rows if r['pit_crossing']=='True')
    calendar=historical_calendar(root/'data'/'lemans_2025_neutralizations_replay.csv')
    out=[]
    for assumption in (72.0,68.0):
        for seed in range(42,72):
            cfg=RaceConfig(n_simulations=1,seed=seed,energy_per_green_lap_mj=assumption)
            _,ts,cs,_=np.random.SeedSequence(seed).spawn(1)[0].spawn(4)
            noise=np.random.default_rng(ts).exponential(1,size=math.ceil((86400+5000)/cfg.traffic_interval_s)+1)
            car=_race(cfg,Strategy(),calendar,cs,noise,replay_pit_laps=markers,replay_laps=len(rows))
            out.append({'green_mj_per_lap':assumption,'seed':seed,'deficit_mj':car.deficit,'deficit_laps':car.penalties,'finish_s':car.time,'penalty_s_per_deficit_lap':cfg.deficit_penalty_s})
    path=root/'data'/'energy_assumption_comparison_2025.csv'
    with path.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
    for value in (72.,68.):
        group=[r for r in out if r['green_mj_per_lap']==value]
        print(value,'simulations_with_deficit',sum(r['deficit_mj']>0 for r in group),'max_deficit',round(max(r['deficit_mj'] for r in group),3),'median_finish_s',round(float(np.median([r['finish_s'] for r in group])),3))
    print('Output',path)
if __name__=='__main__':main()
