"""Synthetic fixture checks for lap and pit consistency."""
import csv
from pathlib import Path
import pytest
from scripts.compare_spa_validation import read_pits

ROOT = Path(__file__).resolve().parents[1]

def test_synthetic_pits_match_lap_markers():
    root = Path(__file__).resolve().parent / 'fixtures'
    with (root/'synthetic_pits.csv').open(encoding='utf-8') as f: pits = list(csv.DictReader(f))
    with (root/'synthetic_laps.csv').open(encoding='utf-8') as f: laps = list(csv.DictReader(f))
    assert [int(p['after_lap']) for p in pits] == [int(l['lap']) for l in laps if l['pit_crossing'] == 'True']

def test_synthetic_laps_have_consistent_elapsed_times():
    with (Path(__file__).resolve().parent/'fixtures/synthetic_laps.csv').open(encoding='utf-8') as f: rows = list(csv.DictReader(f))
    elapsed = 0
    for row in rows:
        elapsed += float(row['lap_time_s'])
        assert float(row['elapsed_s']) == pytest.approx(elapsed)


def test_synthetic_pit_clock_consistency():
    from datetime import datetime
    with (Path(__file__).resolve().parent/'fixtures/synthetic_pits.csv').open(encoding='utf-8') as f: rows = list(csv.DictReader(f))
    for row in rows:
        start=datetime.strptime(row['pit_in_local'], '%H:%M:%S.%f')
        end=datetime.strptime(row['pit_out_local'], '%H:%M:%S.%f')
        assert (end-start).total_seconds() == pytest.approx(float(row['pit_duration_s']))
