"""Validated simulation inputs."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .circuits import get_circuit

class RaceConfig(BaseModel):
    """Shared race conditions; defaults are illustrative assumptions."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    circuit_id: Literal["lemans_2025", "spa_2025", "fuji_2025"] = "lemans_2025"
    duration_hours: Literal[6, 12, 24] = 24
    n_simulations: int = Field(default=1000, ge=1, le=2000)
    seed: int = Field(default=42, ge=0)
    base_lap_s: float = Field(default=209, gt=0)
    stint_energy_limit_mj: float = Field(default=896, gt=0)
    energy_per_green_lap_mj: float = Field(default=68, gt=0)
    reserve_mj: float = Field(default=15, ge=0)
    track_mean_c: float = 26
    track_amplitude_c: float = Field(default=12, ge=0)
    temperature_peak_local_hour: float = Field(default=15, ge=0, lt=24)
    start_local_hour: float = Field(default=16, ge=0, lt=24)
    # Weather is opt-in: existing dry scenarios preserve their random streams.
    weather_enabled: bool = False
    weather_initial: Literal["dry", "damp", "rain"] = "dry"
    weather_interval_s: float = Field(default=900, ge=60)
    weather_transition: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]] = ((0.90, 0.09, 0.01), (0.15, 0.70, 0.15), (0.02, 0.18, 0.80))
    rain_sc_multiplier: float = Field(default=1.5, ge=0, le=10)
    rain_fcy_multiplier: float = Field(default=1.5, ge=0, le=10)
    rain_vsc_multiplier: float = Field(default=1.5, ge=0, le=10)
    sc_rate_per_hour: float = Field(default=0.04, ge=0)
    vsc_before_sc_probability: float = Field(default=0, ge=0, le=1)
    vsc_duration_s: float = Field(default=690, gt=0)
    slow_zone_rate_per_hour: float = Field(default=5/24, ge=0)
    fcy_rate_per_hour: float = Field(default=11/24, ge=0)
    fcy_duration_s: float = Field(default=161.05, gt=0)
    fcy_lap_extra_s: float = Field(default=400, ge=0)
    sc_duration_s: float = Field(default=2361, gt=0)
    slow_zone_duration_s: float = Field(default=402, gt=0)
    sc_lap_extra_s: float = Field(default=220, ge=0)
    slow_zone_extra_s: float = Field(default=12, ge=0)
    pit_lane_loss_s: float = Field(default=35, ge=0)
    full_refuel_time_s: float = Field(default=40, gt=0)
    docking_time_s: float = Field(default=1.2, ge=0)
    tyre_service_s: float = Field(default=18, ge=0)
    pit_sigma_s: float = Field(default=1.5, ge=0)
    traffic_mean_s: float = Field(default=1, ge=0)
    traffic_interval_s: float = Field(default=60, gt=0)
    sc_pit_closed_s: float = Field(default=0, ge=0)
    sc_pit_lane_factor: float = Field(default=1, ge=0, le=1)
    deficit_penalty_s: float = Field(default=60, ge=0)

    @model_validator(mode="before")
    @classmethod
    def circuit_defaults(cls, value):
        if not isinstance(value, dict): return value
        data = dict(value)
        profile = get_circuit(data.get("circuit_id", "lemans_2025"))
        defaults = {"duration_hours":profile.duration_hours, "start_local_hour":profile.start_local_hour, "base_lap_s":profile.base_lap_s,
                    "stint_energy_limit_mj":profile.energy_limit_mj, "energy_per_green_lap_mj":profile.energy_per_lap_mj,
                    "pit_lane_loss_s":profile.pit_lane_loss_s, "docking_time_s":profile.docking_time_s,
                    "fcy_lap_extra_s":profile.fcy_lap_extra_s, "sc_lap_extra_s":profile.sc_lap_extra_s}
        defaults.update(profile.event_defaults)
        for key, val in defaults.items(): data.setdefault(key, val)
        return data

    @model_validator(mode="after")
    def check_energy(self):
        if any(any(p < 0 or p > 1 for p in row) or abs(sum(row) - 1) > 1e-9 for row in self.weather_transition):
            raise ValueError("Each weather transition row must contain probabilities summing to one")
        if self.reserve_mj >= self.stint_energy_limit_mj or self.energy_per_green_lap_mj > self.stint_energy_limit_mj:
            raise ValueError("Energy capacity must allow a green lap and reserve must be below capacity")
        return self

class Strategy(BaseModel):
    """Driver-controlled strategy."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    lift_fraction: float = Field(default=0, ge=0, le=0.10)
    lift_penalty_s_at_10pct: float = Field(default=1.8, ge=0)
    tyre_compound: Literal["soft", "medium", "hard", "wet"] = "medium"
    tyre_max_stints: int = Field(default=2, ge=1, le=3)
    weather_reactive: bool = False
    weather_min_laps: int = Field(default=3, ge=0, le=5000)
    weather_dry_stable_s: float = Field(default=600, ge=0, le=86400)
    weather_slick_compound: Literal["soft", "medium", "hard"] = "medium"
    opportunistic_sc: bool = False
    sc_pit_threshold_fraction: float = Field(default=0.5, ge=0, le=1)
