"""Integrity checks for sourced Fuji data and profile assumptions."""
import csv
from datetime import datetime
from pathlib import Path
import pytest
from src.engine.models import RaceConfig
ROOT = Path(__file__).resolve().parents[1]

def test_fuji_replay_laps_match_official_total_and_sectors():
    with (ROOT/'data/fuji_2025_ferrari_83_laps.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    assert [int(r['lap']) for r in rows] == list(range(1,203))
    times=[float(r['lap_time_s']) for r in rows]
    assert sum(times) == pytest.approx(21697.156, abs=.001)
    assert min(times) == pytest.approx(91.566, abs=.001)
    for row in rows:
        assert sum(float(row[f'sector_{i}_s']) for i in (1,2,3)) == pytest.approx(float(row['lap_time_s']),abs=.001)

def test_fuji_official_pit_durations_and_markers():
    with (ROOT/'data/fuji_2025_ferrari_83_pits.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    assert [int(r['after_lap']) for r in rows] == [25,69,71,78,120,164]
    for row in rows:
        a=datetime.strptime(row['pit_in_local'],'%H:%M:%S.%f')
        b=datetime.strptime(row['pit_out_local'],'%H:%M:%S.%f')
        assert (b-a).total_seconds() == pytest.approx(float(row['pit_duration_s']),abs=.001)

def test_fuji_calibration_and_circuit_isolation():
    f=RaceConfig(circuit_id='fuji_2025')
    assert (f.duration_hours,f.start_local_hour,f.stint_energy_limit_mj)==(6,11,893)
    assert f.base_lap_s==91.5 and f.energy_per_green_lap_mj==20
    assert f.sc_rate_per_hour == pytest.approx(.5)
    assert f.fcy_rate_per_hour == pytest.approx(5/6)
    assert RaceConfig().start_local_hour == 16
    assert RaceConfig(circuit_id='fuji_2025',start_local_hour=10).start_local_hour == 10
