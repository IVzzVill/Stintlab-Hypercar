import math
import pytest
import numpy as np
from src.engine.models import RaceConfig, Strategy
from src.engine.physics import track_temperature, tyre_penalty, consume_energy, refuel_energy
from src.engine.events import Event, event_state, make_calendar
from src.engine.simulator import compare, simulate
from src.engine.metrics import classify

def test_temperature_extrema():
    assert track_temperature(0, start_hour=15) == pytest.approx(38)
    assert track_temperature(12*3600, start_hour=15) == pytest.approx(14)

def test_tyres_degrade_monotonically():
    for compound in ("soft", "medium", "hard"):
        p = [tyre_penalty(i, compound, 26) for i in range(80)]
        assert all(x <= y for x, y in zip(p, p[1:]))

def test_energy_balance_and_deficit():
    remaining, deficit = consume_energy(10, 15)
    assert (remaining, deficit) == (-5, 5)
    assert refuel_energy(remaining, 100, 10, 3) == 25
    assert refuel_energy(25, 100, 10, 20) == 100

def test_events_priority_and_seed():
    events = (Event(0, 10, "slow"), Event(2, 5, "sc"))
    assert [event_state(events, t) for t in (1, 3, 11)] == ["slow", "sc", "green"]
    def calendar():
        seed = np.random.SeedSequence(12).spawn(1)[0]
        return make_calendar(np.random.default_rng(seed), 10000, 1, 2, 100, 50)
    assert calendar() == calendar()

def test_time_finish_and_common_flag():
    c = RaceConfig(duration_hours=6, n_simulations=2, sc_rate_per_hour=0, fcy_rate_per_hour=0, slow_zone_rate_per_hour=0, pit_sigma_s=0, traffic_mean_s=0)
    a = Strategy()
    result = compare(c, a, a)
    assert result["summary"]["ties"] == 2
    for x, y in zip(result["a"], result["b"]):
        assert x["finish_s"] >= 6*3600
        assert x["laps"] == y["laps"] and x["finish_s"] == y["finish_s"]
    assert simulate(c, a) == simulate(c, a)

def test_classification():
    assert classify({"laps": 10, "finish_s": 100}, {"laps": 9, "finish_s": 90}) == 1
    assert classify({"laps": 10, "finish_s": 100}, {"laps": 10, "finish_s": 99}) == -1
    assert classify({"laps": 10, "finish_s": 100}, {"laps": 10, "finish_s": 100}) == 0


def test_finish_metrics_stop_at_flag():
    from src.engine.simulator import _Car, _finish
    car = _Car(30, 0, 3, 1, [10, 20, 30], [], 9, 2, 99, [(0, 0, 1), (2, 1, 3), (9, 2, 99)], [{}, {}, {}])
    finished = _finish(car, 15)
    assert finished["laps"] == 2
    assert finished["deficit_mj"] == 2
    assert finished["penalties"] == 1
    assert finished["energy_saved_mj"] == 3


def test_shared_traffic_produces_identical_races_without_pit_noise():
    c = RaceConfig(duration_hours=6, n_simulations=3, pit_sigma_s=0, traffic_mean_s=2)
    result = compare(c, Strategy(), Strategy())
    assert result["summary"]["ties"] == 3
    assert result == compare(c, Strategy(), Strategy())


def test_opportunistic_sc_pit_and_closed_pit():
    from src.engine.simulator import _race
    cfg = RaceConfig(duration_hours=6, n_simulations=1, pit_sigma_s=0, traffic_mean_s=0, sc_lap_extra_s=0)
    strategy = Strategy(opportunistic_sc=True, sc_pit_threshold_fraction=0.9)
    calendar = (Event(0, 6000, "sc"),)
    noise = np.zeros(1000)
    car = _race(cfg, strategy, calendar, np.random.SeedSequence(9), noise)
    assert any(p["opportunistic"] for p in car.pits)
    closed = cfg.model_copy(update={"sc_pit_closed_s": 6000})
    car_closed = _race(closed, strategy, calendar, np.random.SeedSequence(9), noise)
    assert not any(p["opportunistic"] and p["time_s"] < 6000 for p in car_closed.pits)
    assert any(p["emergency"] for p in car_closed.pits)


def test_shared_traffic_reproducible_even_with_different_strategies():
    cfg = RaceConfig(duration_hours=6, n_simulations=2, seed=123, pit_sigma_s=0)
    assert compare(cfg, Strategy(), Strategy(lift_fraction=0.04)) == compare(cfg, Strategy(), Strategy(lift_fraction=0.04))



def test_le_mans_2025_reference_profile():
    """Aggregate regression bound, not independent validation of the model."""
    config = RaceConfig(n_simulations=10, seed=42)
    results = simulate(config, Strategy())['results']
    assert 382 <= np.median([row['laps'] for row in results]) <= 392
    assert 29 <= np.median([len(row['pits']) for row in results]) <= 34
    assert config.stint_energy_limit_mj == 896
    assert config.docking_time_s == 1.2


def test_last_stop_partial_refuel_and_no_extra_crossing():
    from src.engine.simulator import _race
    cfg = RaceConfig(duration_hours=6, n_simulations=1, sc_rate_per_hour=0, fcy_rate_per_hour=0, slow_zone_rate_per_hour=0, pit_sigma_s=0, traffic_mean_s=0)
    car = _race(cfg, Strategy(), (), np.random.SeedSequence(4), np.zeros(1000))
    assert sum(t >= 21600 for t in car.crossings) == 1
    assert car.pits[-1]['partial']
    assert 0 < car.pits[-1]['refill_mj'] < cfg.stint_energy_limit_mj
    assert car.deficit == 0


def test_final_lap_can_use_reserve_without_unnecessary_stop():
    from src.engine.simulator import _race
    cfg = RaceConfig(duration_hours=6, n_simulations=1, base_lap_s=216, stint_energy_limit_mj=100, energy_per_green_lap_mj=1, reserve_mj=1, sc_rate_per_hour=0, fcy_rate_per_hour=0, slow_zone_rate_per_hour=0, traffic_mean_s=0, pit_sigma_s=0, track_amplitude_c=0)
    car = _race(cfg, Strategy(tyre_compound='hard'), (), np.random.SeedSequence(1), np.zeros(1000))
    assert not car.pits
    assert car.deficit == 0


def test_real_2025_lap_dataset_integrity():
    import csv
    from pathlib import Path
    data = Path(__file__).resolve().parents[1] / 'data' / 'lemans_2025_83_all_laps.csv'
    with data.open(newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    assert [int(row['lap']) for row in rows] == list(range(1, 388))
    assert sum(row['pit_crossing'] == 'True' for row in rows) == 32
    previous = 0.0
    for row in rows:
        elapsed = float(row['elapsed_s'])
        lap = float(row['lap_time_s'])
        assert elapsed - previous == pytest.approx(lap, abs=.002)
        assert sum(float(row[f'sector{i}_s']) for i in (1, 2, 3)) == pytest.approx(lap, abs=.003)
        previous = elapsed
    assert previous == pytest.approx(86573.332, abs=.001)


def test_full_course_yellow_priority():
    events = (Event(0, 10, "slow"), Event(1, 9, "fcy"), Event(2, 8, "sc"))
    assert [event_state(events, t) for t in (0, 1, 2, 10)] == ["slow", "fcy", "sc", "green"]

def test_replay_neutralization_intervals():
    import csv
    from pathlib import Path
    p=Path(__file__).resolve().parents[1]/"data"/"lemans_2025_neutralizations_replay.csv"
    with p.open(encoding="utf-8", newline="") as f: rows=list(csv.DictReader(f))
    assert sum(r["kind"]=="sc" for r in rows)==1
    assert sum(r["kind"]=="fcy" for r in rows)==11
    assert sum(r["kind"]=="slow" for r in rows)==5
    assert sum(float(r["duration_s"]) for r in rows if r["kind"]=="slow")==pytest.approx(2009,abs=2)
    assert sum(float(r["duration_s"]) for r in rows if r["kind"]=="sc")==pytest.approx(2361,abs=2)


def test_lap_event_begins_midway_and_ends_midway():
    from src.engine.simulator import _integrate_lap
    cfg = RaceConfig(fcy_lap_extra_s=100)
    lap, energy, states = _integrate_lap(0, 100, (Event(50, 100, 'fcy'),), cfg)
    assert lap == pytest.approx(125)
    assert states == pytest.approx({'green': 75, 'fcy': 50})
    assert energy == pytest.approx(.9125)


def test_lap_event_after_green_finish_and_boundary():
    from src.engine.simulator import _integrate_lap
    cfg = RaceConfig(fcy_lap_extra_s=100)
    lap, energy, states = _integrate_lap(0, 100, (Event(100, 200, 'fcy'),), cfg)
    assert lap == pytest.approx(100) and energy == pytest.approx(1)
    assert states == {'green': pytest.approx(100)}
    lap, _, states = _integrate_lap(0, 100, (Event(0, 200, 'fcy'),), cfg)
    assert lap == pytest.approx(200) and states['fcy'] == pytest.approx(200)


def test_lap_overlapping_events_priority_and_duration():
    from src.engine.simulator import _integrate_lap
    cfg = RaceConfig(fcy_lap_extra_s=100, sc_lap_extra_s=100)
    lap, energy, states = _integrate_lap(0, 100, (Event(0, 100, 'fcy'), Event(25, 75, 'sc')), cfg)
    assert lap == pytest.approx(150)
    assert states == pytest.approx({'fcy': 50, 'sc': 50, 'green': 50})
    assert energy == pytest.approx(.8)


def test_lap_short_event_has_proportional_effect():
    from src.engine.simulator import _integrate_lap
    cfg = RaceConfig(fcy_lap_extra_s=100)
    lap, energy, _ = _integrate_lap(0, 100, (Event(20, 21, 'fcy'),), cfg)
    assert lap == pytest.approx(100.5)
    assert energy == pytest.approx(.99825)


def test_sector_durations_and_partial_zone():
    from src.engine.simulator import _integrate_sectors
    cfg = RaceConfig(slow_zone_extra_s=30)
    total, factor, states, sectors = _integrate_sectors(0, 100, (), cfg)
    assert total == pytest.approx(100)
    assert [x['time_s'] for x in sectors] == pytest.approx([16, 38, 46])
    total, factor, states, sectors = _integrate_sectors(0, 100, (Event(0, 1000, 'slow', (2,)),), cfg)
    assert sectors[0]['state_seconds'] == {'green': pytest.approx(16)}
    assert sectors[1]['state_seconds']['slow'] == pytest.approx(49.4)
    assert sectors[2]['state_seconds'] == {'green': pytest.approx(46)}
    assert total == pytest.approx(111.4)
    assert factor == pytest.approx(.981)


def test_historical_calendar_origin_and_order():
    from scripts.compare_historical_2025 import historical_calendar
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / 'data' / 'lemans_2025_neutralizations_replay.csv'
    events = historical_calendar(path)
    assert len(events) == 17
    assert all(e.end_s > e.start_s for e in events)
    sc = next(e for e in events if e.kind == 'sc')
    assert sc.start_s == pytest.approx(40308.990, abs=.002)
    assert sc.end_s - sc.start_s == pytest.approx(2361.254, abs=.002)


def test_sector_boundary_neutralization():
    from src.engine.simulator import _integrate_sectors
    cfg = RaceConfig(fcy_lap_extra_s=100)
    total, _, _, sectors = _integrate_sectors(0, 100, (Event(16, 20, 'fcy'),), cfg)
    assert sectors[0]['time_s'] == pytest.approx(16)
    assert sectors[1]['state_seconds']['fcy'] == pytest.approx(4)
    assert total == pytest.approx(102)


def test_historical_slow_zone_sector_mapping():
    from scripts.compare_historical_2025 import slow_zone_sectors, historical_calendar
    from pathlib import Path
    assert slow_zone_sectors('NEXT SLOW AT MP 5, SLOW AT ZONE 3 (MP 6)') == (2,)
    assert slow_zone_sectors('NEXT SLOW AT MP 11, SLOW AT ZONES 4, 5 (MP 12, MP 17)') == (2, 3)
    assert slow_zone_sectors('NEXT SLOW AT MP 29, SLOW AT ZONE 8 (MP 30)') == (3,)
    with pytest.raises(ValueError): slow_zone_sectors('UNKNOWN ZONE')
    path=Path(__file__).resolve().parents[1]/'data'/'lemans_2025_neutralizations_replay.csv'
    events=historical_calendar(path)
    assert [e.sectors for e in events if e.kind=='slow'] == [(2,), (3,), (2,3), (1,), (1,)]
    assert all(e.sectors is None for e in events if e.kind in ('fcy','sc'))


def test_position_zone_eight_uses_length_and_speed_limit():
    from src.engine.simulator import _integrate_position, TRACK_EDGES_M, SECTOR_EDGES_M
    cfg = RaceConfig()
    total, factor, states, sectors = _integrate_position(0, 209, (Event(0, 1000, 'slow', (3,), (8,)),), cfg)
    length = TRACK_EDGES_M[8] - TRACK_EDGES_M[7]
    green_speed = (SECTOR_EDGES_M[3] - SECTOR_EDGES_M[2]) / (209 * .46)
    assert length == pytest.approx(1029.35)
    assert total == pytest.approx(209 + length / (80/3.6) - length / green_speed)
    assert states['slow'] == pytest.approx(length / (80/3.6))
    assert factor < 1
    assert 'slow' not in sectors[0]['state_seconds']
    assert 'slow' not in sectors[1]['state_seconds']


def test_slow_zone_inactive_when_passed_before_activation():
    from src.engine.simulator import _integrate_position
    cfg=RaceConfig()
    lap, _, states, _ = _integrate_position(0, 209, (Event(300, 400, 'slow', (3,), (8,)),), cfg)
    assert lap == pytest.approx(209)
    assert 'slow' not in states


def test_slow_zone_mid_segment_activation_and_precedence():
    from src.engine.simulator import _integrate_position
    cfg=RaceConfig()
    all_slow=Event(0,1000,'slow',(3,),(8,))
    baseline,_,_,_=_integrate_position(0,209,(all_slow,),cfg)
    late,_,states,_=_integrate_position(0,209,(Event(185,1000,'slow',(3,),(8,)),),cfg)
    assert 209 < late < baseline
    _,_,states,_=_integrate_position(0,209,(all_slow,Event(0,1000,'sc')),cfg)
    assert 'slow' not in states and states['sc'] > 0


def test_le_mans_estimated_zone_edges_respect_published_loop_order():
    from src.engine.simulator import TRACK_EDGES_M, SECTOR_EDGES_M
    assert len(TRACK_EDGES_M) == 10
    assert all(a < b for a, b in zip(TRACK_EDGES_M, TRACK_EDGES_M[1:]))
    assert TRACK_EDGES_M[2] == pytest.approx(1899.09)
    assert TRACK_EDGES_M[2] < 3754 < TRACK_EDGES_M[3] < TRACK_EDGES_M[4] < SECTOR_EDGES_M[2] < TRACK_EDGES_M[5]
    assert TRACK_EDGES_M[7:9] == pytest.approx((11475.05, 12504.4))


def test_sensitivity_scenarios_preserve_order_and_vary_one_boundary():
    from scripts.sensitivity_slow_zones_2025 import scenarios, RANGES
    from src.engine.simulator import TRACK_EDGES_M
    cases=list(scenarios(TRACK_EDGES_M))
    assert len(cases)==11
    assert cases[0][2]==TRACK_EDGES_M
    for name,label,edges in cases[1:]:
        assert label in {'low','high'}
        assert all(a<b for a,b in zip(edges,edges[1:]))
        assert [i for i,(a,b) in enumerate(zip(edges,TRACK_EDGES_M)) if a!=b]==[RANGES[name][0]]


def test_factorial_geometries_cover_combinations_and_respect_order():
    from scripts.factorial_slow_zones_2025 import geometries, NAMES, SEEDS
    from src.engine.simulator import TRACK_EDGES_M
    cases=list(geometries(TRACK_EDGES_M))
    assert len(cases)==33 and cases[0][0]=='baseline'
    labels=[label for label, _ in cases[1:]]
    assert len(set(labels))==32 and all(len(label)==len(NAMES) for label in labels)
    assert len(SEEDS)==30 and len(set(SEEDS))==30
    assert all(all(a<b for a,b in zip(edges,edges[1:])) for _,edges in cases)


def test_factorial_results_are_complete_and_paired():
    import csv
    from pathlib import Path
    from scripts.factorial_slow_zones_2025 import SEEDS
    path=Path(__file__).resolve().parents[1]/'data'/'slow_zone_factorial_2025.csv'
    with path.open(encoding='utf8',newline='') as f: rows=list(csv.DictReader(f))
    assert len(rows)==33*len(SEEDS)
    grouped={}
    for row in rows:
        grouped.setdefault(row['geometry'],set()).add(int(row['seed']))
        assert int(row['paired_laps'])==370
    assert len(grouped)==33
    assert all(seeds==set(SEEDS) for seeds in grouped.values())
    assert all(int(r['delta_laps'])==0 and int(r['delta_pits'])==0 and float(r['delta_mae_s'])==0 for r in rows if r['geometry']=='baseline')


def test_replay_forces_pit_markers_and_exact_lap_count():
    from src.engine.simulator import _race
    cfg=RaceConfig(duration_hours=6,n_simulations=1,traffic_mean_s=0,pit_sigma_s=0,deficit_penalty_s=0)
    car=_race(cfg,Strategy(),(),np.random.SeedSequence(12),np.zeros(1000),replay_pit_laps=frozenset({2,5}),replay_laps=8)
    assert len(car.crossings)==8
    assert [p['after_lap'] for p in car.pits]==[2,5]
    assert car.trace[2]['lap_time_s'] > car.trace[1]['lap_time_s']


def test_replay_records_deficit_and_does_not_add_unplanned_stops():
    from src.engine.simulator import _race
    cfg=RaceConfig(duration_hours=6,n_simulations=1,traffic_mean_s=0,pit_sigma_s=0,stint_energy_limit_mj=100,energy_per_green_lap_mj=90,reserve_mj=0,deficit_penalty_s=0)
    car=_race(cfg,Strategy(),(),np.random.SeedSequence(1),np.zeros(1000),replay_pit_laps=frozenset({3}),replay_laps=4)
    assert [p['after_lap'] for p in car.pits]==[3]
    assert car.deficit>0 and car.penalties>0


def test_replay_rejects_incomplete_or_invalid_schedule():
    from src.engine.simulator import _race
    cfg=RaceConfig(n_simulations=1)
    with pytest.raises(ValueError): _race(cfg,Strategy(),(),np.random.SeedSequence(1),np.zeros(10),replay_pit_laps=frozenset({1}))
    with pytest.raises(ValueError): _race(cfg,Strategy(),(),np.random.SeedSequence(1),np.zeros(10),replay_pit_laps=frozenset({4}),replay_laps=4)


def test_aligned_pits_dataset_matches_real_markers():
    import csv
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'data'
    with (root/'lemans_2025_aligned_pits_comparison.csv').open(encoding='utf8',newline='') as f: rows=list(csv.DictReader(f))
    assert len(rows)==387
    assert sum(r['real_pit_entry_marker']=='True' for r in rows)==32
    assert all((rows[i]['sim_pit_service_before_lap']=='True')==(rows[i-1]['real_pit_entry_marker']=='True') for i in range(1,len(rows)))


def test_reference_energy_profile_has_no_deficit_in_historical_replay():
    import csv
    from pathlib import Path
    from scripts.compare_historical_2025 import historical_calendar
    from src.engine.simulator import _race
    root=Path(__file__).resolve().parents[1]
    with (root/'data'/'lemans_2025_83_all_laps.csv').open(encoding='utf8',newline='') as f:
        rows=list(csv.DictReader(f))
    pits=frozenset(int(r['lap']) for r in rows if r['pit_crossing']=='True')
    cfg=RaceConfig(n_simulations=1,seed=42)
    _,ts,cs,_=np.random.SeedSequence(42).spawn(1)[0].spawn(4)
    noise=np.random.default_rng(ts).exponential(1,size=math.ceil((86400+5000)/cfg.traffic_interval_s)+1)
    car=_race(cfg,Strategy(),historical_calendar(root/'data'/'lemans_2025_neutralizations_replay.csv'),cs,noise,replay_pit_laps=pits,replay_laps=387)
    assert cfg.energy_per_green_lap_mj==68
    assert cfg.deficit_penalty_s>0
    assert car.deficit==pytest.approx(0) and car.penalties==0
    assert len(car.pits)==32
    for pit in car.pits:
        assert pit['refill_mj']==pytest.approx(pit['refill_s']*cfg.stint_energy_limit_mj/cfg.full_refuel_time_s)
        assert pit['energy_before_mj']+pit['refill_mj']<=cfg.stint_energy_limit_mj+1e-8


def test_reference_energy_detects_unachievable_long_stint():
    from src.engine.simulator import _race
    cfg=RaceConfig(n_simulations=1,pit_sigma_s=0,traffic_mean_s=0)
    car=_race(cfg,Strategy(),(),np.random.SeedSequence(2),np.zeros(1000),replay_pit_laps=frozenset(),replay_laps=14)
    assert car.deficit>0 and car.penalties>0


def test_factorial_energy_profiles_match_geometries_and_seeds():
    import csv
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'data'
    def read(name):
        with (root/name).open(encoding='utf8',newline='') as f:
            return {(r['geometry'],r['seed']):r for r in csv.DictReader(f)}
    old=read('slow_zone_factorial_2025_72mj.csv')
    new=read('slow_zone_factorial_2025_68mj.csv')
    comparison=read('slow_zone_factorial_energy_comparison.csv')
    assert len(old)==990 and old.keys()==new.keys()==comparison.keys()
    for key in old:
        a,b,c=old[key],new[key],comparison[key]
        assert all(a[f'{x}_m']==b[f'{x}_m'] for x in ('Z4','Z12','A7-1','A8-1','SCLB'))
        assert int(c['delta_laps_68_minus_72'])==int(b['laps'])-int(a['laps'])
        assert int(c['delta_pits_68_minus_72'])==int(b['pits'])-int(a['pits'])
        assert float(c['delta_mae_68_minus_72_s'])==pytest.approx(float(b['mae_370_s'])-float(a['mae_370_s']),abs=1e-6)


def test_official_pit_lane_durations_match_clock_and_total():
    import csv
    from pathlib import Path
    path=Path(__file__).resolve().parents[1]/'data'/'lemans_2025_83_official_pits.csv'
    with path.open(encoding='utf8',newline='') as f: rows=list(csv.DictReader(f))
    def clock(s):
        h,m,sec=s.split(':');return int(h)*3600+int(m)*60+float(sec)
    assert len(rows)==32
    assert [int(x['stop_number']) for x in rows]==list(range(1,33))
    for row in rows:
        assert (clock(row['pit_out_local'])-clock(row['pit_in_local']))%86400 == pytest.approx(float(row['pit_lane_duration_s']),abs=.001)
    assert sum(float(r['pit_lane_duration_s']) for r in rows)==pytest.approx(2710.234,abs=.001)


def test_replay_pit_losses_are_explicit_and_validated():
    from src.engine.simulator import _race
    cfg=RaceConfig(n_simulations=1,traffic_mean_s=0,pit_sigma_s=0)
    schedule=frozenset({2,5});losses={2:46.987,5:47.123}
    car=_race(cfg,Strategy(),(),np.random.SeedSequence(4),np.zeros(1000),replay_pit_laps=schedule,replay_laps=8,replay_pit_losses=losses)
    assert [x['service_s'] for x in car.pits]==pytest.approx([46.987,47.123])
    with pytest.raises(ValueError):
        _race(cfg,Strategy(),(),np.random.SeedSequence(4),np.zeros(1000),replay_pit_laps=schedule,replay_laps=8,replay_pit_losses={2:-1})


def test_vsc_is_preceding_sc_and_has_separate_priority_and_pace():
    from src.engine.events import Event, event_state, make_calendar
    from src.engine.simulator import _integrate_lap
    cfg = RaceConfig(circuit_id="spa_2025", n_simulations=1)
    calendar = make_calendar(np.random.default_rng(27), 10000, 2, 0, 100, 10, 0, 10, 1, 50)
    scs = [e for e in calendar if e.kind == "sc"]
    vscs = [e for e in calendar if e.kind == "vsc"]
    assert scs and len(scs) == len(vscs)
    assert all(any(v.end_s == sc.start_s and v.start_s == max(0, sc.start_s - 50) for v in vscs) for sc in scs)
    assert event_state((Event(0, 100, "slow"), Event(0, 100, "fcy"), Event(0, 100, "vsc")), 5) == "vsc"
    assert event_state((Event(0, 100, "vsc"), Event(0, 100, "sc")), 5) == "sc"
    duration, _, states = _integrate_lap(0, 100, (Event(0, 1000, "vsc"),), cfg)
    assert duration == pytest.approx(100 + cfg.fcy_lap_extra_s)
    assert states == {"vsc": pytest.approx(duration)}
    with pytest.raises(ValueError):
        make_calendar(np.random.default_rng(1), 100, 1, 0, 1, 1, vsc_probability=2)

def test_vsc_calendar_reproducible_and_disabled_for_lemans():
    from src.engine.events import make_calendar
    def make(seed): return make_calendar(np.random.default_rng(seed), 20000, 1, 0, 100, 10, .5, 80, 2/3, 690)
    assert make(8) == make(8)
    assert RaceConfig().vsc_before_sc_probability == 0


def test_refuel_plan_exact_arithmetic_partial_and_full():
    from src.engine.physics import plan_refuel
    partial = plan_refuel(100, 900, 60, 4, 20, 40)
    assert partial['target_mj'] == 260
    assert partial['refill_mj'] == 160
    assert partial['refill_s'] == pytest.approx(160 / 22.5)
    assert partial['refuel_time_saved_s'] == pytest.approx((900 - 260) / 22.5)
    assert partial['partial']
    full = plan_refuel(100, 900, 60, 20, 20, 40)
    assert full['target_mj'] == 900 and full['refill_mj'] == 800
    assert full['refuel_time_saved_s'] == 0 and not full['partial']
    assert full['refill_s'] == pytest.approx(800 / 22.5)

def test_refuel_plan_handles_existing_energy_and_deficit():
    from src.engine.physics import plan_refuel
    no_refill = plan_refuel(500, 900, 60, 4, 20, 40)
    assert no_refill['refill_mj'] == 0
    assert no_refill['refuel_time_saved_s'] == pytest.approx(400 / 22.5)
    deficit = plan_refuel(-10, 900, 60, 4, 20, 40)
    assert deficit['refill_mj'] == 270
    assert deficit['refuel_time_saved_s'] == pytest.approx(640 / 22.5)
    with pytest.raises(ValueError): plan_refuel(901, 900, 60, 4, 20, 40)

def test_simulated_stop_records_splash_and_full_counterfactual():
    from src.engine.simulator import _race
    cfg = RaceConfig(duration_hours=6, n_simulations=1, sc_rate_per_hour=0, fcy_rate_per_hour=0, slow_zone_rate_per_hour=0, pit_sigma_s=0, traffic_mean_s=0)
    car = _race(cfg, Strategy(), (), np.random.SeedSequence(4), np.zeros(1000))
    stop = car.pits[-1]
    assert stop['partial'] and stop['refuel_time_saved_s'] > 0
    assert stop['target_mj'] == pytest.approx(min(cfg.stint_energy_limit_mj, stop['estimated_laps_left'] * cfg.energy_per_green_lap_mj + cfg.reserve_mj))
    assert stop['full_refill_s'] - stop['refill_s'] == pytest.approx(stop['refuel_time_saved_s'])
    assert car.pits[0]['partial'] is False and car.pits[0]['refuel_time_saved_s'] == 0
    assert car.deficit == 0

def test_forced_replay_loss_does_not_report_unrealized_time_saved():
    from src.engine.simulator import _race
    cfg = RaceConfig(n_simulations=1, pit_sigma_s=0, traffic_mean_s=0)
    car = _race(cfg, Strategy(), (), np.random.SeedSequence(1), np.zeros(1000), replay_pit_laps=frozenset({2}), replay_laps=4, replay_pit_losses={2: 10.0})
    assert car.pits[0]['partial']
    assert car.pits[0]['refuel_time_saved_s'] == 0
