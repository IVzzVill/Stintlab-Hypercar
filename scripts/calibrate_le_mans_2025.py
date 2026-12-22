"""Reproduce the exploratory aggregate calibration described in the report."""
import numpy as np
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import simulate

if __name__ == '__main__':
    for base in (208, 211, 213, 215):
        config = RaceConfig(n_simulations=30, seed=42, base_lap_s=base)
        runs = simulate(config, Strategy())['results']
        print(f"base={base}s median_laps={np.median([r['laps'] for r in runs]):.1f} median_pits={np.median([len(r['pits']) for r in runs]):.1f}")
