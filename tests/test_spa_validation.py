"""Checks for the sourced Spa pit data and independent validation sample."""
import csv
from pathlib import Path
import pytest
from scripts.compare_spa_validation import read_pits

ROOT = Path(__file__).resolve().parents[1]

def test_official_pit_data_matches_durations_and_replay_crossings():
    pits = read_pits()
    assert len(pits) == 7
    assert sum(float(p["pit_duration_s"]) for p in pits) == pytest.approx(428.152, abs=.001)
    with (ROOT / "data/spa_2025_ferrari_51_laps.csv").open(encoding="utf-8") as f:
        laps = [float(r["lap_time_s"]) for r in csv.DictReader(f)]
    start = 14*3600 + 52.320
    for pit in pits:
        h, m, s = pit["pit_in_local"].split(":")
        t = int(h)*3600 + int(m)*60 + float(s) - start
        after = int(pit["after_lap"])
        assert sum(laps[:after]) - 6 <= t <= sum(laps[:after+1])

def test_2024_prefix_matches_official_selected_checkpoints():
    with (ROOT / "data/spa_2024_ferrari_51_replay_prefix.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert [int(row["lap"]) for row in rows] == list(range(1, 96))
    times = [float(row["lap_time_s"]) for row in rows]
    assert times[0] == pytest.approx(133.294)
    assert times[1] == pytest.approx(127.467)
    assert times[94] == pytest.approx(129.877)
    assert sum(times) == pytest.approx(14982.890, abs=.001)


def test_2024_official_pit_data_is_consistent():
    from datetime import datetime
    with (ROOT / "data/spa_2024_ferrari_51_pits.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 6
    assert [int(r["stop"]) for r in rows] == list(range(1, 7))
    for row in rows:
        start = datetime.strptime(row["pit_in_local"], "%H:%M:%S.%f")
        stop = datetime.strptime(row["pit_out_local"], "%H:%M:%S.%f")
        assert (stop - start).total_seconds() == pytest.approx(float(row["pit_duration_s"]), abs=.001)
