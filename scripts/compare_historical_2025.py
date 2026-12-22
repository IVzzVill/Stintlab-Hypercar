"""Run a model trajectory against the replay-derived historical calendar."""
import csv, math, re, sys
from itertools import zip_longest
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(root))
from src.engine.models import RaceConfig, Strategy
from src.engine.events import Event
from src.engine.simulator import _race, _finish

# Boundaries follow FL → Z4 → IP1 → Z12 → A7-1 → IP2 → A8-1 → SCLB → PORIN → POROUT → FL.
# Zone 5 spans IP2 and therefore overlaps both timing sectors 2 and 3.
ZONE_SECTORS = {1:(1,), 2:(1,), 3:(2,), 4:(2,), 5:(2,3), 6:(3,), 7:(3,), 8:(3,), 9:(3,)}

def slow_zone_numbers(message):
    """Map the zones in a start message to overlapping timing sectors."""
    match = re.search(r'SLOW AT ZONES?\s+([0-9, ]+)\s*\(', message.upper())
    if not match:
        raise ValueError(f'Unable to identify slow zones: {message}')
    zones = [int(x) for x in re.findall(r'\d+',match.group(1))]
    if not zones or any(z not in ZONE_SECTORS for z in zones):
        raise ValueError(f'Invalid slow zone(s): {zones}')
    return tuple(sorted(zones))

def slow_zone_sectors(message):
    return tuple(sorted({sector for zone in slow_zone_numbers(message) for sector in ZONE_SECTORS[zone]}))

def historical_calendar(path):
    """Message timestamps use UTC; race clock starts 2025-06-14 at 14:00 UTC."""
    start=datetime(2025,6,14,14,0,0,tzinfo=timezone.utc).timestamp()
    with Path(path).open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    return tuple(Event(datetime.fromisoformat(r['start_utc']).timestamp()-start, datetime.fromisoformat(r['end_utc']).timestamp()-start, r['kind'], slow_zone_sectors(r['start_message']) if r['kind']=='slow' else None, slow_zone_numbers(r['start_message']) if r['kind']=='slow' else None) for r in rows)

def main():
    config=RaceConfig(n_simulations=1,seed=42)
    scenario=np.random.SeedSequence(config.seed).spawn(1)[0]
    _,traffic_seed,car_seed,_=scenario.spawn(4)
    noise=np.random.default_rng(traffic_seed).exponential(1.0,size=math.ceil((config.duration_hours*3600+5000)/config.traffic_interval_s)+1)
    calendar=historical_calendar(root/'data/lemans_2025_neutralizations_replay.csv')
    car=_race(config,Strategy(),calendar,car_seed,noise)
    result=_finish(car,config.duration_hours*3600)
    with (root/'data/lemans_2025_83_all_laps.csv').open(encoding='utf-8',newline='') as f: actual=list(csv.DictReader(f))
    output=root/'data/lemans_2025_lap_comparison.csv'
    with output.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(['lap','actual_s','sim_s','delta_s','actual_pit_crossing','sim_state','sim_s1_s','sim_s2_s','sim_s3_s'])
        for real,sim in zip_longest(actual,result['trace']):
            if real is None:
                w.writerow([sim['lap'], '', sim['lap_time_s'], '', '', sim['state'], *[s['time_s'] for s in sim['sectors']]])
            elif sim is None:
                w.writerow([real['lap'], real['lap_time_s'], '', '', real['pit_crossing'], '', '', '', ''])
            else:
                a=float(real['lap_time_s']); b=sim['lap_time_s']
                w.writerow([real['lap'],a,b,b-a,real['pit_crossing'],sim['state'],*[s['time_s'] for s in sim['sectors']]])
    print('Vueltas real/sim:',len(actual),result['laps'],'paradas real/sim:',sum(r['pit_crossing']=='True' for r in actual),len(result['pits']))
    print('MAE por indice de vuelta (sin alinear pits):',round(float(np.mean([abs(x['lap_time_s']-float(y['lap_time_s'])) for x,y in zip(result['trace'],actual)])),3),'s')
    print('comparación:',output)
if __name__=='__main__': main()
