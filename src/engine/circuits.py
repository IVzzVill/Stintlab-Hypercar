"""Versioned circuit reference profiles and their explicit assumptions."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class CircuitProfile(BaseModel):
    """Circuit geometry and initial model parameters, not an official setup."""
    model_config = ConfigDict(frozen=True, extra='forbid', allow_inf_nan=False)
    id: Literal['lemans_2025','spa_2025','fuji_2025']
    name: str
    length_km: float = Field(gt=0)
    sector_edges_m: tuple[float, float, float, float]
    sector_time_shares: tuple[float, float, float]
    duration_hours: Literal[6,12,24]
    start_local_hour: float = Field(default=16, ge=0, lt=24)
    base_lap_s: float = Field(gt=0)
    energy_limit_mj: float = Field(gt=0)
    energy_per_lap_mj: float = Field(gt=0)
    pit_lane_loss_s: float = Field(ge=0)
    docking_time_s: float = Field(ge=0)
    fcy_lap_extra_s: float = Field(ge=0)
    sc_lap_extra_s: float = Field(ge=0)
    event_defaults: dict[str, float] = Field(default_factory=dict)
    reference: str
    geometry_note: str
    @model_validator(mode='after')
    def validate_geometry(self):
        if self.sector_edges_m[0] != 0 or abs(self.sector_edges_m[-1] - self.length_km*1000) > .1:
            raise ValueError('Sector endpoints must match circuit length')
        if not all(a < b for a,b in zip(self.sector_edges_m, self.sector_edges_m[1:])):
            raise ValueError('Sector endpoints must increase')
        if any(x <= 0 for x in self.sector_time_shares) or abs(sum(self.sector_time_shares)-1) > 1e-9:
            raise ValueError('Sector time shares must be positive and sum to one')
        return self

PROFILES = {
    'lemans_2025': CircuitProfile(id='lemans_2025', name='Le Mans · 2025', length_km=13.6257,
        sector_edges_m=(0.,1899.09,7670.63,13625.7), sector_time_shares=(.16,.38,.46),
        duration_hours=24, base_lap_s=209, energy_limit_mj=896, energy_per_lap_mj=68,
        pit_lane_loss_s=35, docking_time_s=1.2, fcy_lap_extra_s=400, sc_lap_extra_s=220,
        reference='Ferrari 499P, Le Mans 2025; BoP 896 MJ.',
        geometry_note='Puntos intermedios publicados; límites de Slow Zone parcialmente estimados.'),
    'fuji_2025': CircuitProfile(id='fuji_2025', name='Fuji Speedway · 2025', length_km=4.563,
        sector_edges_m=(0.,1500.,3000.,4563.), sector_time_shares=(.2414,.3146,.444),
        duration_hours=6, start_local_hour=11, base_lap_s=91.5, energy_limit_mj=893, energy_per_lap_mj=20.,
        pit_lane_loss_s=25, docking_time_s=1.2, fcy_lap_extra_s=113.335, sc_lap_extra_s=100,
        event_defaults={'sc_rate_per_hour': 0.5, 'sc_duration_s': 1167,
                        'fcy_rate_per_hour': 5/6, 'fcy_duration_s': 211,
                        'vsc_before_sc_probability': 2/3, 'vsc_duration_s': 458,
                        'slow_zone_rate_per_hour': 0},
        reference='Fuji 2025; longitud FIA WEC 4,563 km; BoP Ferrari 499P 893 MJ.',
        geometry_note='Fuji 2025 #83: calibración orientativa de ritmo y eventos; límites de sector, energía y boxes estimados.'),
    'spa_2025': CircuitProfile(id='spa_2025', name='Spa-Francorchamps · 2025', length_km=7.004,
        sector_edges_m=(0.,2200.,4800.,7004.), sector_time_shares=(.30,.38,.32),
        duration_hours=6, base_lap_s=124.5, energy_limit_mj=897, energy_per_lap_mj=36,
        pit_lane_loss_s=28, docking_time_s=1.2, fcy_lap_extra_s=189.18, sc_lap_extra_s=130,
        event_defaults={'sc_rate_per_hour': 0.5, 'sc_duration_s': 977,
                        'fcy_rate_per_hour': 0.5, 'fcy_duration_s': 80.2,
                        'vsc_before_sc_probability': 2/3, 'vsc_duration_s': 690,
                        'slow_zone_rate_per_hour': 0},
        reference='Spa 2025, Ferrari #51; ritmo y neutralizaciones orientativos de una carrera; BoP 897 MJ.',
        geometry_note='Límites y reparto de sectores estimados; no hay geometría de Slow Zones validada.'),
}

def get_circuit(circuit_id: str) -> CircuitProfile:
    """Return an immutable known profile or raise a clear error."""
    try: return PROFILES[circuit_id]
    except KeyError as exc: raise ValueError(f'Unknown circuit: {circuit_id}') from exc
