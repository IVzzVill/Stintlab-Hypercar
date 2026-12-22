"""Time-based illustrative race simulator with paired scenarios."""
from dataclasses import dataclass
import math
import numpy as np
from .models import RaceConfig, Strategy
from .events import make_calendar, event_state, make_weather_calendar, weather_state, weather_stable_seconds
from .physics import track_temperature, tyre_penalty, weather_tyre_penalty, consume_energy, refuel_energy, plan_refuel
from .metrics import paired_summary
from .circuits import get_circuit

@dataclass
class _Car:
    time: float
    energy: float
    tyre_age: int
    tyre_stints: int
    crossings: list
    pits: list
    deficit: float
    penalties: int
    energy_saved: float
    snapshots: list
    trace: list

def _integrate_lap(start_s: float, green_lap_s: float, calendar: tuple, config: RaceConfig) -> tuple[float, float, dict[str, float]]:
    """Integrate lap progress over event boundaries with uniform speed approximation.

    Work is measured in green-lap seconds. Energy factor is weighted by distance
    (work), not elapsed time. Event priority is resolved at each boundary.
    """
    extras = {"green": 0.0, "slow": config.slow_zone_extra_s, "fcy": config.fcy_lap_extra_s, "vsc": config.fcy_lap_extra_s, "sc": config.sc_lap_extra_s}
    factors = {"green": 1.0, "slow": 0.95, "fcy": 0.65, "vsc": 0.65, "sc": 0.55}
    boundaries = sorted({v for e in calendar for v in (e.start_s, e.end_s) if v > start_s})
    elapsed = 0.0
    work_left = green_lap_s
    energy_work = 0.0
    states: dict[str, float] = {}
    for boundary in boundaries + [math.inf]:
        now = start_s + elapsed
        state = event_state(calendar, now)
        rate = green_lap_s / (green_lap_s + extras[state])
        duration = min(boundary - now, work_left / rate)
        work = duration * rate
        states[state] = states.get(state, 0.0) + duration
        energy_work += work * factors[state]
        elapsed += duration
        work_left -= work
        if work_left <= 1e-9:
            break
    return elapsed, energy_work / green_lap_s, states

# Metres from the finish line. 2025 i1, i2, Porsche in/out and lap length
# are published; other boundaries are provisional assumptions, not surveyed.
TRACK_EDGES_M = (0.0, 900.0, 1899.09, 4500.0, 6000.0, 8400.0, 10300.0, 11475.05, 12504.4, 13625.7)
SECTOR_EDGES_M = (0.0, 1899.09, 7670.63, 13625.7)

def _integrate_position(start_s: float, green_lap_s: float, calendar: tuple, config: RaceConfig) -> tuple[float, float, dict[str, float], list[dict]]:
    """Integrate track position and clock through spatial and time boundaries.

    Unmeasured zone edges are assumptions; green speed is constant per timing
    sector and a geographically active Slow Zone has an 80 km/h speed cap.
    """
    profile=get_circuit(config.circuit_id)
    if config.circuit_id != "lemans_2025" and any(e.zones is not None for e in calendar):
        raise ValueError("Slow Zone geometry is not available for this circuit")
    shares=profile.sector_time_shares
    sector_edges=profile.sector_edges_m
    extras={"green":0.,"slow":config.slow_zone_extra_s,"fcy":config.fcy_lap_extra_s,"vsc":config.fcy_lap_extra_s,"sc":config.sc_lap_extra_s}
    factors={"green":1.,"slow":.95,"fcy":.65,"vsc":.65,"sc":.55}
    times=sorted({x for e in calendar for x in (e.start_s,e.end_s) if x>start_s})
    elapsed=0.; energy=0.; totals={}; records=[]
    for sector,share in enumerate(shares,1):
        x=sector_edges[sector-1]; end=sector_edges[sector]
        base_speed=(end-x)/(green_lap_s*share)
        sector_time=0.; states={}
        while x < end-1e-7:
            now=start_s+elapsed
            zone=min(9,next((i+1 for i in range(9) if x < TRACK_EDGES_M[i+1]-1e-7),9))
            active=[e for e in calendar if e.start_s<=now<e.end_s and (e.sectors is None or sector in e.sectors) and (e.kind!='slow' or e.zones is None or zone in e.zones)]
            state=event_state(tuple(active),now)
            spatial_slow=state=='slow' and any(e.kind=='slow' and e.zones is not None and zone in e.zones for e in active)
            speed=min(base_speed,80/3.6) if spatial_slow else base_speed*green_lap_s/(green_lap_s+extras[state])
            edge=min(end,TRACK_EDGES_M[zone])
            next_time=next((t for t in times if t>now+1e-8),math.inf)
            duration=min((edge-x)/speed,next_time-now)
            distance=min(edge-x,duration*speed)
            if duration<=0: raise RuntimeError("No forward progress")
            states[state]=states.get(state,0.)+duration
            totals[state]=totals.get(state,0.)+duration
            energy+=share*distance/(end-sector_edges[sector-1])*factors[state]
            x+=distance; elapsed+=duration; sector_time+=duration
        records.append({"sector":sector,"time_s":sector_time,"state_seconds":states})
    return elapsed,energy,totals,records

def _integrate_sectors(start_s: float, green_lap_s: float, calendar: tuple, config: RaceConfig) -> tuple[float, float, dict[str, float], list[dict]]:
    """Integrate three timing sectors, retaining event boundaries and priorities.

    Slow-zone sector mappings are optional; an unspecified mapping applies
    across the lap as an explicit approximation.
    """
    if any(e.kind == "slow" and e.zones is not None for e in calendar):
        return _integrate_position(start_s, green_lap_s, calendar, config)
    shares = get_circuit(config.circuit_id).sector_time_shares
    elapsed = 0.0
    factor = 0.0
    totals: dict[str, float] = {}
    sectors = []
    for sector, share in enumerate(shares, 1):
        active = tuple(e for e in calendar if e.sectors is None or sector in e.sectors)
        scaled = config.model_copy(update={"slow_zone_extra_s": config.slow_zone_extra_s * share, "fcy_lap_extra_s": config.fcy_lap_extra_s * share, "sc_lap_extra_s": config.sc_lap_extra_s * share})
        duration, energy_factor, states = _integrate_lap(start_s + elapsed, green_lap_s * share, active, scaled)
        sectors.append({"sector": sector, "time_s": duration, "state_seconds": states})
        for state, seconds in states.items(): totals[state] = totals.get(state, 0.0) + seconds
        elapsed += duration
        factor += energy_factor * share
    return elapsed, factor, totals, sectors

def _race(config: RaceConfig, strategy: Strategy, calendar: tuple, seed: np.random.SeedSequence, traffic: np.ndarray, *, weather: tuple = (), replay_pit_laps: frozenset[int] | None = None, replay_laps: int | None = None, replay_pit_losses: dict[int, float] | None = None) -> _Car:
    """Simulate a race; optional replay forces pit markers and a lap count.

    Replay is a diagnostic conditioned on known future data, not a racing policy.
    """
    if (replay_pit_laps is None) != (replay_laps is None):
        raise ValueError("Replay needs both pit laps and total laps")
    if replay_pit_losses is not None and (replay_pit_laps is None or set(replay_pit_losses) != set(replay_pit_laps) or any(not math.isfinite(x) or x < 0 for x in replay_pit_losses.values())):
        raise ValueError("Replay pit losses must be finite and match pit laps")
    if replay_laps is not None and (replay_laps <= 0 or any(lap < 1 or lap >= replay_laps for lap in replay_pit_laps)):
        raise ValueError("Invalid replay pit lap or lap count")
    rng = np.random.default_rng(seed)
    c = _Car(0.0, config.stint_energy_limit_mj, 0, 1, [], [], 0.0, 0, 0.0, [], [])
    limit = config.duration_hours * 3600
    current_compound = strategy.tyre_compound
    slick_compound = strategy.tyre_compound if strategy.tyre_compound != "wet" else strategy.weather_slick_compound
    # Each first crossing after the duration is at or after the common flag.
    while (len(c.crossings) < replay_laps if replay_laps is not None else (not c.crossings or c.time < limit)):
        if len(c.crossings) > 5000: raise RuntimeError("Simulation exceeded safety horizon")
        lap_start = c.time
        state = event_state(calendar, c.time)
        factor = {"green": 1.0, "slow": 0.95, "fcy": 0.65, "vsc": 0.65, "sc": 0.55}[state]
        nominal = config.energy_per_green_lap_mj * factor
        demand = nominal * (1 - strategy.lift_fraction)
        # Pit before the next lap when a reserve would be breached. No initial pit.
        active_sc = [e for e in calendar if e.kind == "sc" and e.start_s <= c.time < e.end_s]
        pit_open = not active_sc or all(c.time - e.start_s >= config.sc_pit_closed_s for e in active_sc)
        opportunistic = (strategy.opportunistic_sc and state == "sc" and pit_open
                         and c.energy <= config.stint_energy_limit_mj * strategy.sc_pit_threshold_fraction)
        final_lap_guaranteed = c.time + config.base_lap_s >= limit
        # Reserve for a full green lap: no assumption about future events.
        minimum_demand = config.energy_per_green_lap_mj * (1 - strategy.lift_fraction)
        minimum = minimum_demand if final_lap_guaranteed else minimum_demand + config.reserve_mj
        observed_weather = weather_state(weather, c.time)
        estimated_laps_left = max(0, math.ceil((limit - c.time) / config.base_lap_s))
        requested_compound = current_compound
        if config.weather_enabled and strategy.weather_reactive and weather and c.crossings and pit_open:
            if observed_weather == "rain" and current_compound != "wet" and estimated_laps_left > strategy.weather_min_laps:
                requested_compound = "wet"
            elif observed_weather == "dry" and current_compound == "wet" and weather_stable_seconds(weather, c.time) >= strategy.weather_dry_stable_s:
                requested_compound = slick_compound
        weather_change = requested_compound != current_compound
        should_pit = (len(c.crossings) in replay_pit_laps if replay_pit_laps is not None else bool(c.crossings and (c.energy < minimum or opportunistic or weather_change)))
        if should_pit:
            rate = config.stint_energy_limit_mj / config.full_refuel_time_s
            # Conservative upper bound on laps left: lap durations are at least base_lap_s.
            laps_left = replay_laps - len(c.crossings) if replay_laps is not None else max(1, math.ceil((limit - c.time) / config.base_lap_s))
            green_demand = config.energy_per_green_lap_mj * (1 - strategy.lift_fraction)
            energy_before = c.energy
            plan = plan_refuel(c.energy, config.stint_energy_limit_mj, green_demand, laps_left, config.reserve_mj, config.full_refuel_time_s)
            refill_mj, refill_s = plan["refill_mj"], plan["refill_s"]
            change = c.tyre_stints >= strategy.tyre_max_stints or weather_change
            old_compound = current_compound
            lane_loss = config.pit_lane_loss_s * (config.sc_pit_lane_factor if state == "sc" else 1)
            service = lane_loss + config.docking_time_s + refill_s + (config.tyre_service_s if change else 0)
            service = (replay_pit_losses[len(c.crossings)] if replay_pit_losses is not None else max(0.0, service + float(rng.normal(0, config.pit_sigma_s))))
            c.time += service
            if change and weather_change: current_compound = requested_compound
            c.energy = refuel_energy(c.energy, config.stint_energy_limit_mj, rate, refill_s)
            c.pits.append({"after_lap": len(c.crossings), "time_s": c.time, "tyres_changed": change, "tyre_from": old_compound, "tyre_to": current_compound, "weather_change": weather_change, "opportunistic": opportunistic, "emergency": not pit_open, "energy_before_mj": energy_before, "refill_mj": refill_mj, "refill_s": refill_s, "full_refill_s": plan["full_refill_s"], "refuel_time_saved_s": plan["refuel_time_saved_s"] if replay_pit_losses is None else 0.0, "estimated_laps_left": laps_left, "target_mj": plan["target_mj"], "service_s": service, "partial": plan["partial"]})
            if change:
                c.tyre_age = 0
                c.tyre_stints = 1
            else: c.tyre_stints += 1
            state = event_state(calendar, c.time)
            factor = {"green": 1.0, "slow": 0.95, "fcy": 0.65, "vsc": 0.65, "sc": 0.55}[state]
            nominal = config.energy_per_green_lap_mj * factor
            demand = nominal * (1 - strategy.lift_fraction)
        temperature = track_temperature(c.time, config.track_mean_c, config.track_amplitude_c, config.temperature_peak_local_hour, config.start_local_hour)
        local_hour = (config.start_local_hour + c.time / 3600) % 24
        night = local_hour < 6 or local_hour >= 20
        index = min(int(c.time / config.traffic_interval_s), len(traffic) - 1)
        traffic_loss = float(traffic[index]) * config.traffic_mean_s * (1.5 if night else 1)
        track_state = weather_state(weather, c.time)
        lap = config.base_lap_s + weather_tyre_penalty(current_compound, track_state) + tyre_penalty(c.tyre_age, current_compound, temperature) + strategy.lift_penalty_s_at_10pct * strategy.lift_fraction / .1 + traffic_loss
        lap, factor, state_seconds, sectors = _integrate_sectors(c.time, lap, calendar, config)
        nominal = config.energy_per_green_lap_mj * factor
        demand = nominal * (1 - strategy.lift_fraction)
        state = next(iter(state_seconds)) if len(state_seconds) == 1 else "mixed"
        c.energy, deficit = consume_energy(c.energy, demand)
        c.deficit += deficit
        c.energy_saved += nominal - demand
        if deficit:
            c.penalties += 1
            lap += config.deficit_penalty_s
        c.time += lap
        c.tyre_age += 1
        c.crossings.append(c.time)
        c.snapshots.append((c.deficit, c.penalties, c.energy_saved))
        c.trace.append({"lap": len(c.crossings), "lap_time_s": c.time - lap_start, "tyre_age_laps": c.tyre_age, "energy_mj": c.energy, "temperature_c": temperature, "weather": track_state, "tyre_compound": current_compound, "state": state, "state_seconds": state_seconds, "sectors": sectors})
    return c

def _finish(car: _Car, flag_s: float) -> dict:
    """Resolve the first crossing at or after the common flag."""
    for i, crossing in enumerate(car.crossings):
        if crossing >= flag_s:
            deficit, penalties, saved = car.snapshots[i]
            return {"laps": i + 1, "finish_s": crossing, "pits": [p for p in car.pits if p["time_s"] <= crossing], "deficit_mj": deficit, "penalties": penalties, "energy_saved_mj": saved, "trace": car.trace[:i + 1]}
    raise RuntimeError("Missing finish crossing")

def _seeds(config: RaceConfig):
    return np.random.SeedSequence(config.seed).spawn(config.n_simulations)

def _scenario_calendar(config, event_seed):
    horizon = config.duration_hours * 3600 + 5000
    weather = ()
    if config.weather_enabled:
        weather_seed = np.random.SeedSequence([*event_seed.generate_state(4), 0x57454154])
        weather = make_weather_calendar(np.random.default_rng(weather_seed), horizon, config.weather_initial, config.weather_interval_s, config.weather_transition)
    calendar = make_calendar(np.random.default_rng(event_seed), horizon, config.sc_rate_per_hour, config.slow_zone_rate_per_hour, config.sc_duration_s, config.slow_zone_duration_s, config.fcy_rate_per_hour, config.fcy_duration_s, config.vsc_before_sc_probability, config.vsc_duration_s, weather, config.rain_sc_multiplier, config.rain_fcy_multiplier, config.rain_vsc_multiplier)
    return calendar, weather

def compare(config: RaceConfig, strategy_a: Strategy, strategy_b: Strategy) -> dict:
    """Compare strategies using a shared event calendar and common race flag."""
    results_a, results_b = [], []
    for scenario in _seeds(config):
        event_seed, traffic_seed, a_seed, b_seed = scenario.spawn(4)
        traffic = np.random.default_rng(traffic_seed).exponential(1.0, size=math.ceil((config.duration_hours*3600 + 5000) / config.traffic_interval_s) + 1)
        calendar, weather = _scenario_calendar(config, event_seed)
        a = _race(config, strategy_a, calendar, a_seed, traffic, weather=weather)
        b = _race(config, strategy_b, calendar, b_seed, traffic, weather=weather)
        duration = config.duration_hours * 3600
        flag = min(next(t for t in a.crossings if t >= duration), next(t for t in b.crossings if t >= duration))
        results_a.append(_finish(a, flag)); results_b.append(_finish(b, flag))
    median_laps = float(np.median([r["laps"] for r in results_a]))
    closest_laps = min(abs(x["laps"] - median_laps) for x in results_a)
    candidates = [i for i, r in enumerate(results_a) if abs(r["laps"] - median_laps) == closest_laps]
    median_time = float(np.median([results_a[i]["finish_s"] for i in candidates]))
    representative = min(candidates, key=lambda i: abs(results_a[i]["finish_s"] - median_time))
    trace_a = results_a[representative]["trace"]
    trace_b = results_b[representative]["trace"]
    for row in results_a + results_b: row.pop("trace")
    return {"a": results_a, "b": results_b, "summary": paired_summary(results_a, results_b), "seed": config.seed, "representative": {"scenario_index": representative, "a": trace_a, "b": trace_b}}

def simulate(config: RaceConfig, strategy: Strategy) -> dict:
    """Simulate a single strategy with a self-defined race flag."""
    results = []
    for scenario in _seeds(config):
        event_seed, traffic_seed, car_seed = scenario.spawn(3)
        traffic = np.random.default_rng(traffic_seed).exponential(1.0, size=math.ceil((config.duration_hours*3600 + 5000) / config.traffic_interval_s) + 1)
        calendar, weather = _scenario_calendar(config, event_seed)
        car = _race(config, strategy, calendar, car_seed, traffic, weather=weather)
        results.append(_finish(car, config.duration_hours * 3600))
    for row in results: row.pop("trace")
    return {"results": results, "seed": config.seed}
