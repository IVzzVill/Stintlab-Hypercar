"""Synthetic fixture integrity and Fuji profile assumptions."""
import csv
from datetime import datetime
from pathlib import Path
import pytest
from src.engine.models import RaceConfig
ROOT = Path(__file__).resolve().parents[1]

def test_synthetic_laps_match_sectors():
    with (Path(__file__).resolve().parent/'fixtures/synthetic_laps.csv').open(encoding='utf-8', newline='') as f: rows=list(csv.DictReader(f))
    assert [int(r['lap']) for r in rows] == [1, 2, 3, 4]
    for row in rows:
        assert sum(float(row[f'sector{i}_s']) for i in (1,2,3)) == pytest.approx(float(row['lap_time_s']))

def test_synthetic_pit_durations_and_markers():
    with (Path(__file__).resolve().parent/'fixtures/synthetic_pits.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
    assert [int(r['after_lap']) for r in rows] == [2, 4]
    for row in rows:
        a=datetime.strptime(row['pit_in_local'],'%H:%M:%S.%f')
        b=datetime.strptime(row['pit_out_local'],'%H:%M:%S.%f')
        assert (b-a).total_seconds() == pytest.approx(float(row['pit_duration_s']))

def test_fuji_calibration_and_circuit_isolation():
    f=RaceConfig(circuit_id='fuji_2025')
    assert (f.duration_hours,f.start_local_hour,f.stint_energy_limit_mj)==(6,11,893)
    assert f.base_lap_s==91.5 and f.energy_per_green_lap_mj==20
    assert f.sc_rate_per_hour == pytest.approx(.5)
    assert f.fcy_rate_per_hour == pytest.approx(5/6)
    assert RaceConfig().start_local_hour == 16
    assert RaceConfig(circuit_id='fuji_2025',start_local_hour=10).start_local_hour == 10
