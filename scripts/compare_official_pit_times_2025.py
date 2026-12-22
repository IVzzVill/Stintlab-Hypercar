"""Compare a conditioned replay with official pit-lane durations and explicit baseline."""
import csv,math,sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from src.engine.models import RaceConfig,Strategy
from src.engine.simulator import _race
from scripts.compare_historical_2025 import historical_calendar

def read(name):
    with (root/'data'/name).open(encoding='utf8',newline='') as f:return list(csv.DictReader(f))

def run(reference_s=30.0):
    actual=read('lemans_2025_83_all_laps.csv'); official=read('lemans_2025_83_official_pits.csv')
    markers=[int(r['lap']) for r in actual if r['pit_crossing']=='True']
    if len(official)!=32 or len(markers)!=32:raise ValueError('Expected 32 pit records')
    if abs(sum(float(r['pit_lane_duration_s']) for r in official)-2710.234)>.001:raise ValueError('Invalid official total')
    if any(float(r['pit_lane_duration_s'])<reference_s for r in official):raise ValueError('Reference exceeds pit duration')
    losses={lap:float(stop['pit_lane_duration_s'])-reference_s for lap,stop in zip(markers,official)}
    cfg=RaceConfig(n_simulations=1,seed=42)
    _,ts,cs,_=np.random.SeedSequence(42).spawn(1)[0].spawn(4)
    noise=np.random.default_rng(ts).exponential(1,size=math.ceil((86400+5000)/cfg.traffic_interval_s)+1)
    car=_race(cfg,Strategy(),historical_calendar(root/'data/lemans_2025_neutralizations_replay.csv'),cs,noise,replay_pit_laps=frozenset(markers),replay_laps=387,replay_pit_losses=losses)
    err=np.array([x['lap_time_s']-float(r['lap_time_s']) for x,r in zip(car.trace,actual)])
    return actual,official,car,err

def main():
    for baseline in (25.,30.,32.):
        actual,official,car,err=run(baseline)
        print('reference',baseline,'MAE',round(float(np.mean(abs(err))),3),'finish_delta',round(car.time-float(actual[-1]['elapsed_s']),3),'deficit',round(car.deficit,3),'violations',car.penalties)
        if baseline==30:
            out=root/'data/lemans_2025_official_pit_comparison.csv'
            with out.open('w',encoding='utf8',newline='') as f:
                w=csv.writer(f);w.writerow(['lap','actual_lap_s','sim_lap_s','delta_s','actual_pit_marker','sim_pit_before_lap','official_pit_duration_s','assumed_net_loss_s','sim_state'])
                by_lap={p['after_lap']:s for p,s in zip(car.pits,official)}
                for a,x in zip(actual,car.trace):
                    lap=int(a['lap']); stop=by_lap.get(lap-1); duration=float(stop['pit_lane_duration_s']) if stop else None
                    w.writerow([lap,a['lap_time_s'],x['lap_time_s'],x['lap_time_s']-float(a['lap_time_s']),a['pit_crossing'],bool(stop),duration if stop else '',duration-baseline if stop else '',x['state']])
            print('output',out)
if __name__=='__main__':main()
