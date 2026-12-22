"""Compare 2025 FIA pit times and an unfitted 2024 replay prefix.

Archives are third-party recordings; the 2024 recording ends under red.
"""
import csv
import json
import math
import statistics
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from src.engine.events import Event
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import _race
from scripts.validate_spa_2025 import extract

def read_pits():
    with (ROOT / "data/spa_2025_ferrari_51_pits.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    def seconds(time):
        h, m, s = time.split(":")
        return int(h)*3600 + int(m)*60 + float(s)
    for row in rows:
        if abs(seconds(row["pit_out_local"]) - seconds(row["pit_in_local"]) - float(row["pit_duration_s"])) > .0011:
            raise ValueError("Invalid FIA pit duration")
    return rows

def get_2024(path):
    laps, pits, messages = {}, [], {}
    previous = 0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".json") or name.endswith("i.json") or name == "manifest.json": continue
            snap = json.loads(archive.read(name))
            for m in snap.get("messages", []):
                if isinstance(m, list) and len(m) >= 4 and m[1] == "Race Control": messages[(m[0], m[2])] = None
            for car in snap.get("cars", []):
                if car[0] != "51": continue
                if car[7] and car[16][0] and car[7] not in laps: laps[car[7]] = float(car[16][0])
                if car[18] > previous: pits.append(car[7]); previous = car[18]
                break
    if sorted(laps) != list(range(1, 97)) or abs(sum(laps.values()) - 15164.103) > .01:
        raise ValueError("Incomplete or altered 2024 replay")
    # The recorder reports 144.506 on lap 1; the FIA sector analysis gives 133.294.
    laps[1] = 133.294
    if abs(sum(laps[i] for i in range(1, 96)) - 14982.890) > .01:
        raise ValueError("2024 replay does not match the official lap-95 cumulative time")
    start = next(t for t, text in sorted(messages) if text == "GREEN FLAG")
    events, active = [], None
    for timestamp, text in sorted(messages):
        if timestamp < start or text not in ("GREEN FLAG", "FULL COURSE YELLOW", "VIRTUAL SAFETY CAR", "SAFETY CAR", "RED FLAG"): continue
        t = (timestamp - start) / 1000
        if active and t > active[1]: events.append((active[0], active[1], t))
        active = None if text in ("GREEN FLAG", "RED FLAG") else (text, t)
    return laps, pits, events

def simulate_replay(laps, pits, events, pit_losses=None):
    cfg = RaceConfig(circuit_id="spa_2025", seed=42, n_simulations=1)
    calendar = tuple(Event(a, b, "sc" if kind == "SAFETY CAR" else "vsc" if kind == "VIRTUAL SAFETY CAR" else "fcy") for kind, a, b in events)
    traffic = np.random.default_rng(np.random.SeedSequence(42).spawn(1)[0]).exponential(1., 500)
    car = _race(cfg, Strategy(), calendar, np.random.SeedSequence(43), traffic,
                replay_pit_laps=frozenset(pits), replay_laps=len(laps), replay_pit_losses=pit_losses)
    errors = [row["lap_time_s"] - laps[row["lap"]] for row in car.trace]
    return car, statistics.mean(map(abs, errors)), statistics.mean(errors)

def main():
    official = read_pits(); laps, pits, events = extract()
    if [int(r["after_lap"]) for r in official] != pits: raise ValueError("Pit markers do not match replay")
    print("2025 FIA pit durations (s):", [float(r["pit_duration_s"]) for r in official])
    for transit in (20, 25, 30):
        loss = {int(r["after_lap"]): max(0., float(r["pit_duration_s"]) - transit) for r in official}
        car, mae, bias = simulate_replay(laps, pits, events, loss)
        print(f"2025 assumed replaced transit {transit}s: finish={car.time:.3f}, MAE={mae:.3f}, bias={bias:.3f}")
    old_laps, old_pits, old_events = get_2024(ROOT / "data/timing71_spa_2024.zip")
    # Exclude the lap intersecting the red flag: 95 complete laps before suspension.
    prefix = {i: old_laps[i] for i in range(1, 96)}
    car, mae, bias = simulate_replay(prefix, old_pits, old_events)
    green = []
    now = 0.
    for lap, duration in prefix.items():
        end = now + duration
        if lap not in old_pits and lap-1 not in old_pits and not any(a < end and b > now for _, a, b in old_events):
            green.append((lap, duration))
        now = end
    common_green = [(lap, duration) for lap, duration in green if car.trace[lap-1]["state"] == "green"]
    differences = [car.trace[lap-1]["lap_time_s"] - duration for lap, duration in common_green]
    print("2024 prefix laps=95 observed_s=", round(sum(prefix.values()), 3), "simulated_s=", round(car.time,3), "mae_s=", round(mae,3), "bias_s=", round(bias,3))
    print("2024 green filtered n=", len(green), "observed median=", round(statistics.median(t for _,t in green),3), "common green n=", len(common_green), "mean model error=", round(statistics.mean(differences),3))
    print("2024 pits",old_pits)
    out = ROOT / "data/spa_2024_ferrari_51_replay_prefix.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        writer=csv.writer(f); writer.writerow(["lap", "lap_time_s"]); writer.writerows(prefix.items())

if __name__ == "__main__": main()
