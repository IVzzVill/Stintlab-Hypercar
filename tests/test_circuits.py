"""Circuit profiles must not leak Le Mans settings into Spa."""
import pytest
from pydantic import ValidationError
from src.engine.circuits import CircuitProfile, get_circuit
from src.engine.models import RaceConfig, Strategy
from src.engine.events import Event
from src.engine.simulator import _integrate_sectors, simulate

def test_spa_defaults_and_explicit_overrides():
    c=RaceConfig(circuit_id='spa_2025',n_simulations=1)
    assert c.duration_hours==6 and c.stint_energy_limit_mj==897
    assert c.base_lap_s==124.5 and c.energy_per_green_lap_mj==36
    assert get_circuit(c.circuit_id).length_km==pytest.approx(7.004)
    override=RaceConfig(circuit_id='spa_2025',base_lap_s=130,n_simulations=1)
    assert override.base_lap_s==130 and override.stint_energy_limit_mj==897
    assert RaceConfig(n_simulations=1).circuit_id=='lemans_2025'

def test_spa_sector_simulation_and_no_lemans_zone_geometry():
    c=RaceConfig(circuit_id='spa_2025',n_simulations=1)
    total,_,_,sectors=_integrate_sectors(0,100,(),c)
    assert total==pytest.approx(100)
    assert [x['time_s'] for x in sectors]==pytest.approx([30,38,32])
    with pytest.raises(ValueError,match='geometry'):
        _integrate_sectors(0,100,(Event(0,1000,'slow',(2,),(3,)),),c)
    result=simulate(c,Strategy())
    assert result['results'][0]['finish_s']>=21600

def test_profile_validation_and_unknown_id():
    with pytest.raises(ValidationError): RaceConfig(circuit_id='unknown')
    with pytest.raises(ValidationError):
        CircuitProfile(id='spa_2025',name='bad',length_km=7.004,sector_edges_m=(0,3000,2000,7004),sector_time_shares=(.3,.4,.3),duration_hours=6,base_lap_s=126,energy_limit_mj=897,energy_per_lap_mj=36,pit_lane_loss_s=28,docking_time_s=1.2,fcy_lap_extra_s=190,sc_lap_extra_s=130,reference='test',geometry_note='test')


def test_spa_historical_event_defaults_are_overridable_and_do_not_change_lemans():
    spa = RaceConfig(circuit_id="spa_2025", sc_rate_per_hour=0, n_simulations=1)
    assert spa.sc_rate_per_hour == 0
    assert spa.fcy_rate_per_hour == pytest.approx(0.5)
    assert spa.vsc_before_sc_probability == pytest.approx(2 / 3)
    assert spa.slow_zone_rate_per_hour == 0
    assert RaceConfig().sc_rate_per_hour == 0.04
    assert RaceConfig().slow_zone_rate_per_hour == pytest.approx(5 / 24)


def test_spa_reference_laps_match_official_classification():
    import csv
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "data" / "spa_2025_ferrari_51_laps.csv"
    with path.open(encoding="utf-8", newline="") as f:
        laps = list(csv.DictReader(f))
    assert [int(row["lap"]) for row in laps] == list(range(1, 151))
    times = [float(row["lap_time_s"]) for row in laps]
    assert sum(times) == pytest.approx(21667.299, abs=0.001)
    assert min(times) == pytest.approx(123.799, abs=0.001)


def test_fuji_reference_defaults_and_sector_distance():
    profile = get_circuit('fuji_2025')
    cfg = RaceConfig(circuit_id='fuji_2025', n_simulations=1)
    assert profile.length_km == pytest.approx(4.563)
    assert profile.sector_edges_m[-1] == pytest.approx(4563)
    assert cfg.duration_hours == 6 and cfg.start_local_hour == 11 and cfg.stint_energy_limit_mj == 893
    assert cfg.base_lap_s == 91.5 and cfg.energy_per_green_lap_mj == 20
    assert RaceConfig(circuit_id='fuji_2025', base_lap_s=100).base_lap_s == 100
    total, _, _, sectors = _integrate_sectors(0, 100, (), cfg)
    assert total == pytest.approx(100)
    assert [x['time_s'] for x in sectors] == pytest.approx([24.14,31.46,44.4])
    assert simulate(cfg, Strategy())['results'][0]['finish_s'] >= 21600
