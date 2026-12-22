"""Weather chronology, crossover and paired simulation tests."""
import numpy as np
import pytest
from pydantic import ValidationError
from src.engine.events import make_weather_calendar, weather_state, make_calendar
from src.engine.models import RaceConfig, Strategy
from src.engine.physics import weather_tyre_penalty, tyre_penalty
from src.engine.simulator import _scenario_calendar, compare

MATRIX = ((0., 1., 0.), (0., 0., 1.), (1., 0., 0.))

def test_markov_transitions_and_boundaries_are_reproducible():
    def run(seed):
        child = np.random.SeedSequence(seed).spawn(1)[0]
        return make_weather_calendar(np.random.default_rng(child), 250, "dry", 100, MATRIX)
    periods = run(123)
    assert periods == run(123)
    assert [p.state for p in periods] == ["dry", "damp", "rain"]
    assert [weather_state(periods, t) for t in (0, 99.9, 100, 200, 249)] == ["dry", "dry", "damp", "rain", "rain"]
    assert periods[-1].end_s == 250

def test_weather_configuration_validation():
    with pytest.raises(ValidationError): RaceConfig(weather_transition=((1,0,0), (0,0,0), (0,0,1)))
    with pytest.raises(ValidationError): RaceConfig(rain_sc_multiplier=-1)
    with pytest.raises(ValueError): make_weather_calendar(np.random.default_rng(1), 100, "dry", 10, ((1,0,0),))

def test_wet_crossover_and_rain_slows_both_compounds():
    assert weather_tyre_penalty("wet", "dry") > weather_tyre_penalty("medium", "dry")
    assert weather_tyre_penalty("wet", "rain") < weather_tyre_penalty("medium", "rain")
    assert weather_tyre_penalty("wet", "rain") > weather_tyre_penalty("medium", "dry")
    assert tyre_penalty(10, "wet", 25) > tyre_penalty(0, "wet", 25)

def test_shared_scenario_seed_and_identical_strategies_tie():
    cfg = RaceConfig(duration_hours=6, n_simulations=2, seed=18, weather_enabled=True, weather_initial="rain", pit_sigma_s=0)
    def run(): return _scenario_calendar(cfg, np.random.SeedSequence(100))
    assert run() == run()
    result = compare(cfg, Strategy(tyre_compound="wet"), Strategy(tyre_compound="wet"))
    assert result == compare(cfg, Strategy(tyre_compound="wet"), Strategy(tyre_compound="wet"))
    assert result["summary"]["ties"] == 2
    assert result["representative"]["a"] == result["representative"]["b"]
    assert result["representative"]["a"][0]["weather"] == "rain"

def test_rain_changes_event_rates_and_vsc_probability():
    rain = make_weather_calendar(np.random.default_rng(1), 100000, "rain", 100000, ((1,0,0),(0,1,0),(0,0,1)))
    def events(mult, vsc):
        return make_calendar(np.random.default_rng(81), 100000, 1, 0, 20, 10, 1, 20, 0.25, 10, rain, mult, mult, vsc)
    low = events(0, 1)
    high = events(3, 4)
    assert not [e for e in low if e.kind in ("sc", "fcy", "vsc")]
    assert len([e for e in high if e.kind == "sc"]) > 20
    assert len([e for e in high if e.kind == "vsc"]) == len([e for e in high if e.kind == "sc"])
    assert len([e for e in high if e.kind == "fcy"]) > 20


def _reactive_race(strategy, *, enabled=True, calendar=(), closure=0):
    from src.engine.events import WeatherPeriod
    from src.engine.simulator import _race
    weather = (WeatherPeriod(0, 300, "dry"), WeatherPeriod(300, 600, "rain"),
               WeatherPeriod(600, 900, "rain"), WeatherPeriod(900, 1200, "dry"),
               WeatherPeriod(1200, 30000, "dry"))
    cfg = RaceConfig(circuit_id="spa_2025", weather_enabled=enabled, base_lap_s=100,
                     energy_per_green_lap_mj=1, reserve_mj=0, pit_sigma_s=0, traffic_mean_s=0,
                     sc_rate_per_hour=0, fcy_rate_per_hour=0, slow_zone_rate_per_hour=0, sc_pit_closed_s=closure)
    car = _race(cfg, strategy, calendar, np.random.SeedSequence(7), np.zeros(1000), weather=weather)
    return car

def test_reactive_switches_in_pits_then_waits_for_stable_dry():
    car = _reactive_race(Strategy(weather_reactive=True, weather_min_laps=0, weather_dry_stable_s=200))
    changes = [p for p in car.pits if p['weather_change']]
    assert [(p['tyre_from'], p['tyre_to']) for p in changes] == [('medium', 'wet'), ('wet', 'medium')]
    assert changes[0]['time_s'] >= 300 and changes[1]['time_s'] >= 1100
    assert all(p['tyres_changed'] and p['service_s'] >= 18 for p in changes)
    assert {row['tyre_compound'] for row in car.trace} == {'medium', 'wet'}

def test_fixed_disabled_and_min_laps_do_not_switch():
    for strategy, enabled in ((Strategy(), True), (Strategy(weather_reactive=True), False),
                              (Strategy(weather_reactive=True, weather_min_laps=5000), True)):
        car = _reactive_race(strategy, enabled=enabled)
        assert not any(p['weather_change'] for p in car.pits)
        assert all(row['tyre_compound'] == 'medium' for row in car.trace)

def test_reactive_waits_while_sc_pits_closed():
    from src.engine.events import Event
    car = _reactive_race(Strategy(weather_reactive=True, weather_min_laps=0), calendar=(Event(250, 700, 'sc'),), closure=500)
    changes = [p for p in car.pits if p['weather_change']]
    assert changes and changes[0]['tyre_to'] == 'wet'
    assert changes[0]['time_s'] >= 700 and not changes[0]['emergency']

def test_initial_wet_uses_configured_slick_after_dry_stabilizes():
    car = _reactive_race(Strategy(tyre_compound='wet', weather_reactive=True, weather_slick_compound='hard', weather_min_laps=5000, weather_dry_stable_s=200))
    changes = [p for p in car.pits if p['weather_change']]
    assert changes[0]['tyre_from'] == 'wet' and changes[0]['tyre_to'] == 'hard'

def test_paired_fixed_vs_reactive_reproducible():
    cfg = RaceConfig(circuit_id='spa_2025', n_simulations=2, seed=123, weather_enabled=True, weather_initial='rain', pit_sigma_s=0)
    a, b = Strategy(), Strategy(weather_reactive=True, weather_min_laps=0)
    first = compare(cfg, a, b)
    assert first == compare(cfg, a, b)
    assert all(p['tyre_to'] != 'wet' for p in first['a'][0]['pits'])
    assert any(p['tyre_to'] == 'wet' for p in first['b'][0]['pits'])
