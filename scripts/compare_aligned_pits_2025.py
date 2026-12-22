"""Diagnostic comparison conditioned on the #83 pit-crossing lap markers."""
import csv, math, sys
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import _race
from scripts.compare_historical_2025 import historical_calendar

def run():
    with (root/'data/lemans_2025_83_all_laps.csv').open(encoding='utf8',newline='') as f:
        actual=list(csv.DictReader(f))
    markers=frozenset(int(r['lap']) for r in actual if r['pit_crossing']=='True')
    config=RaceConfig(n_simulations=1,seed=42)
    _,traffic_seed,car_seed,_=np.random.SeedSequence(42).spawn(1)[0].spawn(4)
    n=math.ceil((config.duration_hours*3600+5000)/config.traffic_interval_s)+1
    noise=np.random.default_rng(traffic_seed).exponential(1,size=n)
    calendar=historical_calendar(root/'data/lemans_2025_neutralizations_replay.csv')
    car=_race(config,Strategy(),calendar,car_seed,noise,replay_pit_laps=markers,replay_laps=len(actual))
    assert {p['after_lap'] for p in car.pits}==markers
    output=root/'data/lemans_2025_aligned_pits_comparison.csv'
    with output.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f);w.writerow(['lap','actual_s','sim_s','delta_s','real_pit_entry_marker','sim_pit_service_before_lap','actual_elapsed_s','sim_elapsed_s','sim_state'])
        for actual_lap,sim_lap,elapsed in zip(actual,car.trace,car.crossings):
            lap=int(actual_lap['lap']); a=float(actual_lap['lap_time_s']);b=sim_lap['lap_time_s']
            w.writerow([lap,a,b,b-a,actual_lap['pit_crossing'],lap-1 in markers,actual_lap['elapsed_s'],elapsed,sim_lap['state']])
    errors=np.array([s['lap_time_s']-float(r['lap_time_s']) for r,s in zip(actual,car.trace)])
    excluded={1}|markers|{i+1 for i in markers}
    normal=[i for i,r in enumerate(actual) if int(r['lap']) not in excluded and float(r['lap_time_s'])<230 and car.trace[i]['state']=='green']
    pit_output=root/'data/lemans_2025_simulated_refuels.csv'
    with pit_output.open('w',encoding='utf8',newline='') as f:
        fields=['after_lap','time_s','energy_before_mj','refill_mj','refill_s','partial','tyres_changed']
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(car.pits)
    print('refuels are model estimates, not observed Ferrari data:',pit_output)
    print('configured deficit penalty (s):',config.deficit_penalty_s)
    print('laps',len(car.trace),'pit markers',len(car.pits),'deficit_MJ',round(car.deficit,3),'infringement_laps',car.penalties)
    print('total actual_s',actual[-1]['elapsed_s'],'simulation_s',round(car.time,3),'delta_s',round(car.time-float(actual[-1]['elapsed_s']),3))
    print('all_laps MAE_s',round(float(np.mean(abs(errors))),3),'median_delta_s',round(float(np.median(errors)),3))
    print('filtered_n',len(normal),'filtered_MAE_s',round(float(np.mean(abs(errors[normal]))),3),'filtered_median_delta_s',round(float(np.median(errors[normal])),3))
    print('csv',output)
if __name__=='__main__':run()
