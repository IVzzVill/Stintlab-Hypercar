"""Reproduce the Fuji #83 comparison from an optional Timing71 archive."""
import csv
import json
import statistics
import sys
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from src.engine.events import Event
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import _race, simulate

ARCHIVE = ROOT / 'data/timing71_fuji_2025.zip'

def extract(path=ARCHIVE):
    laps, pits, messages = {}, [], {}
    previous = 0
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith('.json') or name.endswith('i.json') or name == 'manifest.json': continue
            snap = json.loads(archive.read(name))
            for m in snap.get('messages', []):
                if isinstance(m,list) and len(m)>=4 and m[1]=='Race Control': messages[(m[0],m[2])] = None
            for c in snap.get('cars', []):
                if c[0] != '83': continue
                if c[7] and c[16][0] and c[7] not in laps:
                    laps[c[7]] = (float(c[16][0]), tuple(x[0] for x in (c[10],c[12],c[14])))
                if c[18] > previous: pits.append(c[7]); previous=c[18]
                break
    if sorted(laps) != list(range(1,203)) or abs(sum(v[0] for v in laps.values())-21697.156)>.001 or abs(min(v[0] for v in laps.values())-91.566)>.001 or len(pits)!=6:
        raise ValueError('Replay does not match official #83 classification')
    start=next(t for t,text in sorted(messages) if text=='GREEN FLAG')
    events=[]; active=None
    for timestamp,text in sorted(messages):
        if timestamp<start or text not in ('GREEN FLAG','FULL COURSE YELLOW','VIRTUAL SAFETY CAR','SAFETY CAR','CHEQUERED FLAG'): continue
        t=(timestamp-start)/1000
        if active and t>active[1]: events.append((active[0],active[1],t))
        active=None if text in ('GREEN FLAG','CHEQUERED FLAG') else (text,t)
    return laps,pits,events

def historical(laps,pits,events,config):
    calendar=tuple(Event(a,b, 'sc' if k=='SAFETY CAR' else 'vsc' if k=='VIRTUAL SAFETY CAR' else 'fcy') for k,a,b in events)
    traffic=np.random.default_rng(np.random.SeedSequence(42).spawn(1)[0]).exponential(1,500)
    car=_race(config, Strategy(), calendar, np.random.SeedSequence(43), traffic, replay_pit_laps=frozenset(pits), replay_laps=202)
    errors=[row['lap_time_s']-laps[row['lap']][0] for row in car.trace]
    return car,statistics.mean(map(abs,errors)),statistics.mean(errors)

def main():
    laps,pits,events=extract()
    print('Official #83: laps=202 total_s=21697.156 pits=6 best_s=91.566')
    print('Pit markers:',pits)
    for k,a,b in events: print(f'{k}: {a:.1f}–{b:.1f} s; {b-a:.1f} s')
    green=[]; shares=[]; t=0
    for i,(dt,sectors) in sorted(laps.items()):
        end=t+dt
        if i not in pits and i-1 not in pits and not any(a<end and b>t for _,a,b in events):
            green.append(dt)
            if all(isinstance(x,(int,float)) and x>0 for x in sectors) and abs(sum(sectors)-dt)<.01: shares.append([x/dt for x in sectors])
        t=end
    print('Green median, count:',round(statistics.median(green),3),len(green))
    print('Sector share medians:',np.round(np.median(shares,axis=0),4).tolist(),'count',len(shares))
    cfg=RaceConfig(circuit_id='fuji_2025',n_simulations=100,seed=42)
    for energy in (30.5,20.0):
        test=cfg.model_copy(update={'energy_per_green_lap_mj':energy})
        car,mae,bias=historical(laps,pits,events,test)
        print(f'Conditioned energy={energy}: total={car.time:.3f}, lap_MAE={mae:.3f}, bias={bias:.3f}, deficit_MJ={car.deficit:.3f}')
    runs=simulate(cfg,Strategy())['results']
    print('Monte Carlo laps p10/p50/p90:',np.percentile([r['laps'] for r in runs],[10,50,90]).tolist())
    print('Monte Carlo pits p10/p50/p90:',np.percentile([len(r['pits']) for r in runs],[10,50,90]).tolist())
    with (ROOT/'data/fuji_2025_ferrari_83_laps.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(['lap','lap_time_s','sector_1_s','sector_2_s','sector_3_s']);
        for lap,(dt,sectors) in sorted(laps.items()): w.writerow([lap,dt,*sectors])
    with (ROOT/'data/fuji_2025_neutralizations_replay.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(['kind','start_s','end_s']); w.writerows(events)

if __name__=='__main__': main()
