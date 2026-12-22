"""Reproduce Spa comparison from a locally downloaded Timing71 race archive.

Replay timestamps are reconstructed, not an official timing feed.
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
from src.engine.simulator import _race, simulate

ARCHIVE = ROOT / "data/timing71_spa_2025.zip"
START_MS = 1746878452320  # Race Control GREEN FLAG, replay timestamp

def extract(path=ARCHIVE):
    laps, messages, pits = {}, {}, []
    previous_pits = 0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".json") or name.endswith("i.json") or name == "manifest.json":
                continue
            snapshot = json.loads(archive.read(name))
            for message in snapshot.get("messages", []):
                if isinstance(message, list) and len(message) >= 4 and message[1] == "Race Control":
                    messages[(message[0], message[2])] = message
            for car in snapshot.get("cars", []):
                if car[0] != "51":
                    continue
                lap, last = car[7], car[16][0]
                if lap and last and lap not in laps:
                    laps[lap] = float(last)
                if car[18] > previous_pits:
                    pits.append(lap)
                    previous_pits = car[18]
                break
    if sorted(laps) != list(range(1, 151)) or abs(sum(laps.values()) - 21667.299) > .01 or abs(min(laps.values()) - 123.799) > .001 or len(pits) != 7:
        raise ValueError("Replay does not match the official #51 classification")
    # Race-control messages delineate exclusive green, FCY, VSC and SC intervals.
    events, active = [], None
    for (timestamp, text), _ in sorted(messages.items()):
        if timestamp < START_MS: continue
        if text in ("FULL COURSE YELLOW", "VIRTUAL SAFETY CAR", "SAFETY CAR", "GREEN FLAG"):
            t = (timestamp - START_MS) / 1000
            if active is not None:
                kind, start = active
                if t > start: events.append((kind, start, t))
            active = None if text == "GREEN FLAG" else (text, t)
    return laps, pits, events

def run():
    laps, pits, events = extract()
    calendar = tuple(Event(start, end, "sc" if kind == "SAFETY CAR" else "vsc" if kind == "VIRTUAL SAFETY CAR" else "fcy") for kind, start, end in events)
    config = RaceConfig(circuit_id="spa_2025", n_simulations=100, seed=42)
    traffic_seed = np.random.SeedSequence(42).spawn(1)[0]
    traffic = np.random.default_rng(traffic_seed).exponential(1.0, size=500)
    replay = _race(config, Strategy(), calendar, np.random.SeedSequence(43), traffic,
                   replay_pit_laps=frozenset(pits), replay_laps=150)
    errors = [row["lap_time_s"] - laps[row["lap"]] for row in replay.trace]
    # Exclude laps overlapping neutralization or recorded pit transitions.
    green = []
    elapsed = 0
    for lap, time in sorted(laps.items()):
        end = elapsed + time
        overlap = any(start < end and stop > elapsed for _, start, stop in events)
        if not overlap and lap not in pits and lap - 1 not in pits:
            green.append(time)
        elapsed = end
    result = simulate(config, Strategy())["results"]
    print("Official #51: laps=150 total_s=21667.299 pits=7 best_s=123.799")
    print("Replay pit markers:", pits)
    print("Race-control intervals (VSC uses the same speed approximation as FCY):")
    for kind, start, end in events: print(f"  {kind}: {start:.1f} - {end:.1f} s; {end-start:.1f} s")
    print("Observed green-lap median, n:", round(statistics.median(green), 3), len(green))
    print("Conditioned 150-lap replay: total_s, MAE_lap_s, bias_s:",
          round(replay.time, 3), round(statistics.mean(map(abs, errors)), 3), round(statistics.mean(errors), 3))
    print("Monte Carlo laps p10/p50/p90:", np.percentile([r["laps"] for r in result], [10, 50, 90]).tolist())
    print("Monte Carlo pits p10/p50/p90:", np.percentile([len(r["pits"]) for r in result], [10, 50, 90]).tolist())
    out = ROOT / "data/spa_2025_ferrari_51_laps.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f); writer.writerow(["lap", "lap_time_s"]); writer.writerows(sorted(laps.items()))
    print("Exported", out)

if __name__ == "__main__": run()
