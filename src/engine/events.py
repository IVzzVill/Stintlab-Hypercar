"""Shared, time-based event calendars."""
from dataclasses import dataclass
import numpy as np

@dataclass(frozen=True)
class Event:
    start_s: float
    end_s: float
    kind: str
    sectors: tuple[int, ...] | None = None
    zones: tuple[int, ...] | None = None

@dataclass(frozen=True)
class WeatherPeriod:
    start_s: float
    end_s: float
    state: str

WEATHER_STATES = ("dry", "damp", "rain")

def make_weather_calendar(rng, horizon_s, initial, interval_s, transition):
    """Sample a piecewise-constant, shared Markov track-state trajectory."""
    if initial not in WEATHER_STATES or interval_s <= 0 or horizon_s <= 0:
        raise ValueError("Invalid weather calendar parameters")
    if len(transition) != 3 or any(len(row) != 3 or any(not np.isfinite(p) or p < 0 or p > 1 for p in row) or abs(sum(row)-1) > 1e-9 for row in transition):
        raise ValueError("Invalid weather transition matrix")
    periods=[]; state=initial; start=0.0
    while start < horizon_s:
        end=min(start+interval_s,horizon_s)
        periods.append(WeatherPeriod(start,end,state))
        start=end
        if start < horizon_s: state=WEATHER_STATES[int(rng.choice(3,p=transition[WEATHER_STATES.index(state)]))]
    return tuple(periods)

def weather_state(calendar, time_s):
    if not calendar: return "dry"
    # All intervals have equal length except possibly the final one.
    interval=calendar[0].end_s
    index=min(int(max(0,time_s)/interval),len(calendar)-1)
    return calendar[index].state

def weather_stable_seconds(calendar, time_s):
    """Duration of the current uninterrupted state using only past observations."""
    if not calendar: return 0.0
    state = weather_state(calendar, time_s)
    start = time_s
    for period in reversed(calendar):
        if period.start_s > time_s: continue
        if period.state != state: break
        start = period.start_s
    return max(0.0, time_s - start)

def make_calendar(rng: np.random.Generator, horizon_s: float, sc_rate: float, slow_rate: float, sc_duration: float, slow_duration: float, fcy_rate: float = 0, fcy_duration: float = 161, vsc_probability: float = 0, vsc_duration: float = 690, weather: tuple[WeatherPeriod, ...] = (), rain_sc_multiplier: float = 1, rain_fcy_multiplier: float = 1, rain_vsc_multiplier: float = 1) -> tuple[Event, ...]:
    """Sample Poisson starts; optionally precede each SC with a VSC.

    VSCs start no earlier than the simulation horizon and may overlap events.
    """
    if not 0 <= vsc_probability <= 1 or vsc_duration <= 0:
        raise ValueError("Invalid VSC probability or duration")
    events = []
    for kind, rate, duration in (("sc", sc_rate, sc_duration), ("slow", slow_rate, slow_duration), ("fcy", fcy_rate, fcy_duration)):
        if rate <= 0: continue
        t = 0.0
        multiplier = rain_sc_multiplier if kind == "sc" else rain_fcy_multiplier if kind == "fcy" else 1
        ceiling = max(1, multiplier) if weather else 1
        while True:
            t += float(rng.exponential(3600 / (rate * ceiling)))
            if t >= horizon_s: break
            in_rain = bool(weather) and weather_state(weather, t) == "rain"
            if weather and rng.random() >= (multiplier if in_rain else 1) / ceiling: continue
            events.append(Event(t, t + duration, kind))
            probability = min(1.0, vsc_probability * (rain_vsc_multiplier if in_rain else 1))
            if kind == "sc" and probability > 0 and rng.random() < probability:
                events.append(Event(max(0.0, t - vsc_duration), t, "vsc"))
    return tuple(sorted(events, key=lambda event: event.start_s))

def event_state(calendar: tuple[Event, ...], time_s: float) -> str:
    """Resolve overlaps in the order safety car, virtual safety car, full course yellow, slow zone, green."""
    active = {e.kind for e in calendar if e.start_s <= time_s < e.end_s}
    return "sc" if "sc" in active else "vsc" if "vsc" in active else "fcy" if "fcy" in active else "slow" if "slow" in active else "green"
