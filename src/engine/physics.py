"""Illustrative thermal, tyre and virtual energy models."""
import math

TYRES = {"soft": (0.025, 0.0008, 30, 8), "medium": (0.015, 0.00045, 28, 10), "hard": (0.010, 0.00025, 26, 12), "wet": (0.020, 0.0005, 25, 12)}

def track_temperature(elapsed_s: float, mean_c: float = 26, amplitude_c: float = 12, peak_hour: float = 15, start_hour: float = 16) -> float:
    """Track temperature on a 24-hour cycle."""
    return mean_c + amplitude_c * math.cos(2 * math.pi * (start_hour + elapsed_s / 3600 - peak_hour) / 24)

def tyre_penalty(age_laps: int, compound: str, temperature_c: float, k_temp: float = 0.005) -> float:
    """Nonlinear age and thermal time penalty in seconds."""
    if age_laps < 0: raise ValueError("Tyre age cannot be negative")
    a, b, optimum, window = TYRES[compound]
    return a * age_laps + b * age_laps**2 + k_temp * max(0, abs(temperature_c - optimum) - window)**2

def weather_tyre_penalty(compound: str, weather: str) -> float:
    """Illustrative crossover seconds/lap; not measured tyre performance."""
    penalties = {"dry": (0.0, 15.0), "damp": (8.0, 5.0), "rain": (30.0, 10.0)}
    if weather not in penalties: raise ValueError("Unknown weather state")
    return penalties[weather][1 if compound == "wet" else 0]

def consume_energy(energy_mj: float, demand_mj: float) -> tuple[float, float]:
    """Return signed remaining energy and accumulated deficit for this operation."""
    if demand_mj < 0: raise ValueError("Demand cannot be negative")
    remaining = energy_mj - demand_mj
    return remaining, max(0.0, -remaining) - max(0.0, -energy_mj)

def refuel_energy(energy_mj: float, capacity_mj: float, rate_mj_s: float, seconds: float) -> float:
    """Restore energy, paying a negative balance before reaching usable energy."""
    if capacity_mj <= 0 or rate_mj_s < 0 or seconds < 0: raise ValueError("Invalid refuelling inputs")
    return min(capacity_mj, energy_mj + rate_mj_s * seconds)


def plan_refuel(energy_mj: float, capacity_mj: float, demand_per_lap_mj: float, laps_left: int, reserve_mj: float, full_refuel_time_s: float) -> dict:
    """Plan against an estimated lap count, with exact linear refill arithmetic.

    A negative balance is paid first. The caller is responsible for forecasting
    the number of laps; actual race conditions and the flag are not known.
    """
    if not all(math.isfinite(x) for x in (energy_mj, capacity_mj, demand_per_lap_mj, reserve_mj, full_refuel_time_s)):
        raise ValueError("Refuel values must be finite")
    if capacity_mj <= 0 or demand_per_lap_mj < 0 or reserve_mj < 0 or full_refuel_time_s <= 0 or not isinstance(laps_left, int) or laps_left < 0 or energy_mj > capacity_mj:
        raise ValueError("Invalid refuel plan")
    target = min(capacity_mj, laps_left * demand_per_lap_mj + reserve_mj)
    rate = capacity_mj / full_refuel_time_s
    refill = max(0.0, target - energy_mj)
    full_refill = capacity_mj - energy_mj
    return {"estimated_laps_left": laps_left, "target_mj": target, "refill_mj": refill,
            "refill_s": refill / rate, "full_refill_s": full_refill / rate,
            "refuel_time_saved_s": max(0.0, (full_refill - refill) / rate),
            "partial": target < capacity_mj}
