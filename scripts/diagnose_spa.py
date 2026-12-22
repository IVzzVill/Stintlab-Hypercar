"""Investigate conditioned Spa data; uses replay events, not official event log."""
from pathlib import Path
import sys
import statistics
import csv
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.compare_spa_validation import get_2024
from scripts.validate_spa_2025 import extract
from src.engine.models import RaceConfig, Strategy
from src.engine.events import Event
from src.engine.simulator import _race, simulate

def report(year, data, count):
    laps,pits,events=data
    calendar=tuple(Event(a,b,"sc" if k=="SAFETY CAR" else "vsc" if k=="VIRTUAL SAFETY CAR" else "fcy") for k,a,b in events)
    segments={}; now=0
    for i in range(1,count+1):
        end=now+laps[i]
        for kind,start,stop in events:
            if now>=start and end<=stop and i not in pits and i-1 not in pits:
                segments.setdefault(kind,[]).append(laps[i])
        now=end
    print(year,"full-event laps",{k:(len(v),round(statistics.median(v),3)) for k,v in segments.items()})
    for sc_extra in (130.,165.58):
        cfg=RaceConfig(circuit_id="spa_2025",n_simulations=1,sc_lap_extra_s=sc_extra)
        traffic=np.random.default_rng(np.random.SeedSequence(42).spawn(1)[0]).exponential(1,500)
        car=_race(cfg,Strategy(),calendar,np.random.SeedSequence(43),traffic,replay_pit_laps=frozenset(pits),replay_laps=count)
        errors=[r["lap_time_s"]-laps[r["lap"]] for r in car.trace]
        print(year,"SC extra",sc_extra,"total",round(car.time,3),"MAE",round(statistics.mean(map(abs,errors)),3),"bias",round(statistics.mean(errors),3),"deficit MJ",round(car.deficit,3))

def main():
    with (ROOT/"data/spa_2024_ferrari_51_pits.csv").open(encoding="utf-8",newline="") as f:
        print("2024 official pit seconds",[float(r["pit_duration_s"]) for r in csv.DictReader(f)])
    report(2024,get_2024(ROOT/"data/timing71_spa_2024.zip"),95)
    report(2025,extract(),150)
    result=simulate(RaceConfig(circuit_id="spa_2025",n_simulations=100,seed=42),Strategy())["results"]
    print("MC laps p10/p50/p90",np.percentile([r["laps"] for r in result],[10,50,90]).tolist())
    print("MC pits p10/p50/p90",np.percentile([len(r["pits"]) for r in result],[10,50,90]).tolist())
if __name__=="__main__": main()
