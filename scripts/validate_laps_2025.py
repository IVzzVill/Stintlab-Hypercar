"""Compare an official #83 sample with the selected simulated trajectory."""
import csv
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import compare

def main():
    path = Path(__file__).resolve().parents[1] / 'data' / 'lemans_2025_83_laps_2_12.csv'
    with path.open(newline='', encoding='utf-8-sig') as f:
        observed = {int(r['lap']): float(r['lap_time_s']) for r in csv.DictReader(f)}
    print('Comparación descriptiva, no replay ni validación independiente.')
    for penalty in (0, .6, 1.8, 3.0):
        result = compare(RaceConfig(n_simulations=100, seed=42), Strategy(), Strategy(lift_fraction=.04, lift_penalty_s_at_10pct=penalty))
        if penalty == 1.8:
            trace = result['representative']['a']
            predicted = [row['lap_time_s'] for row in trace if row['lap'] in observed]
            real = list(observed.values())
            print(f"Muestra oficial vueltas 2–12: media={np.mean(real):.3f}s, mediana={np.median(real):.3f}s")
            print(f"Escenario representativo simulado: media={np.mean(predicted):.3f}s, mediana={np.median(predicted):.3f}s")
        summary = result['summary']
        print(f"penalización al 10%={penalty:.1f}s/vuelta: A={summary['a_wins']}, B={summary['b_wins']}, empate={summary['ties']}")

if __name__ == '__main__':
    main()
