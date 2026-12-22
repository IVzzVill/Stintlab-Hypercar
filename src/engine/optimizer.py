"""Paired strategy grid search with independent evaluation scenarios.

The optimizer compares each candidate with the same baseline, not a full grid
of rivals. Outcomes are model-dependent and selection is not a guarantee.
"""
from itertools import product
from statistics import mean
from typing import Iterable
import numpy as np
from .models import RaceConfig, Strategy
from .simulator import compare


def strategy_grid(baseline: Strategy, lifts: Iterable[float] = (0.0, 0.04), stints: Iterable[int] = (1, 2, 3), compounds: Iterable[str] = ('soft', 'medium', 'hard'), thresholds: Iterable[float | None] = (None, 0.35, 0.6)) -> list[Strategy]:
    """Build unique candidates, retaining the exact baseline as first option."""
    found = {baseline.model_dump_json(): baseline}
    for lift, stint, compound, threshold in product(lifts, stints, compounds, thresholds):
        item = baseline.model_copy(update={})
        values = item.model_dump()
        values.update(lift_fraction=lift, tyre_max_stints=stint, tyre_compound=compound,
                      opportunistic_sc=threshold is not None,
                      sc_pit_threshold_fraction=0.5 if threshold is None else threshold)
        candidate = Strategy.model_validate(values)
        found.setdefault(candidate.model_dump_json(), candidate)
    return list(found.values())


def _metrics(result: dict) -> dict:
    """Return paired deltas for candidate B versus baseline A."""
    baseline, candidate = result['a'], result['b']
    n = len(baseline)
    same = [b['finish_s'] - a['finish_s'] for a, b in zip(baseline, candidate) if a['laps'] == b['laps']]
    summary = result['summary']
    return {
        'n': n, 'wins': summary['b_wins'], 'losses': summary['a_wins'], 'ties': summary['ties'],
        'win_probability': summary['b_wins'] / n,
        'mean_lap_delta': mean(b['laps'] - a['laps'] for a, b in zip(baseline, candidate)),
        'same_lap_count': len(same), 'same_lap_mean_delta_s': mean(same) if same else None,
        'mean_pit_delta': mean(len(b['pits'])-len(a['pits']) for a,b in zip(baseline,candidate)),
        'deficit_rate': sum(b['deficit_mj'] > 0 for b in candidate)/n,
        'baseline_deficit_rate': sum(a['deficit_mj'] > 0 for a in baseline)/n,
        'mean_energy_saved_mj': mean(b['energy_saved_mj'] for b in candidate),
        'mean_refuel_time_saved_s': mean(sum(p.get('refuel_time_saved_s', 0) for p in b['pits'] if isinstance(p, dict)) for b in candidate),
    }


def _paired(config: RaceConfig, baseline: Strategy, candidate: Strategy) -> dict:
    """Run paired races; an identical policy is compared with itself exactly."""
    result = compare(config, baseline, candidate)
    if candidate == baseline:
        result['b'] = [dict(r) for r in result['a']]
        result['summary'] = {'a_wins': 0, 'b_wins': 0, 'ties': len(result['a'])}
    return _metrics(result)


def explain(strategy: Strategy, baseline: Strategy, metrics: dict) -> str:
    """Explain comparison on independent simulated scenarios in Spanish."""
    delta = metrics['same_lap_mean_delta_s']
    delta_text = ('sin pares con igual número de vueltas' if delta is None else
                  f"{delta:+.1f} s de media en {metrics['same_lap_count']} pares con igual número de vueltas (negativo favorece a la recomendación)")
    stop = (f"parada oportunista con umbral de {strategy.sc_pit_threshold_fraction:.0%} de energía" if strategy.opportunistic_sc else 'sin parada oportunista')
    return (f"Recomendación: {strategy.tyre_compound}, {strategy.tyre_max_stints} stint(s) por juego, "
            f"lift and coast {strategy.lift_fraction:.0%}, {stop}. "
            f"En evaluación independiente: diferencia media {metrics['mean_lap_delta']:+.3f} vueltas frente al baseline; {delta_text}. "
            f"Victorias {metrics['wins']}/{metrics['n']}; riesgo de déficit {metrics['deficit_rate']:.1%} "
            f"(baseline {metrics['baseline_deficit_rate']:.1%}); diferencia media de paradas {metrics['mean_pit_delta']:+.2f}. "
            "Los stints más largos pueden ahorrar cambios de neumáticos a costa de mayor desgaste; "
            "el ahorro energético penaliza el ritmo. Los efectos dependen de los supuestos del modelo.")


def optimize(config: RaceConfig, baseline: Strategy, candidates: Iterable[Strategy] | None = None) -> dict:
    """Search candidates against baseline, then evaluate the winner on new seeds.

    Rank by net paired wins, then mean lap advantage. Ties prefer the baseline
    and then original grid order. Time deltas are shown only at equal distance.
    """
    options = list(candidates) if candidates is not None else strategy_grid(baseline, compounds=("soft", "medium", "hard", "wet") if config.weather_enabled else ("soft", "medium", "hard"))
    unique = {baseline.model_dump_json(): baseline}
    for strategy in options:
        checked = Strategy.model_validate(strategy.model_dump())
        unique.setdefault(checked.model_dump_json(), checked)
    ranking = []
    for candidate in unique.values():
        metrics = _paired(config, baseline, candidate)
        ranking.append({'strategy': candidate.model_dump(mode='json'), 'search': metrics})
    winner = max(ranking, key=lambda item: (item['search']['wins']-item['search']['losses'], item['search']['mean_lap_delta']))
    chosen = Strategy.model_validate(winner['strategy'])
    eval_seed = int(np.random.SeedSequence([config.seed, 0x51A7]).generate_state(1)[0])
    if eval_seed == config.seed:
        eval_seed = (eval_seed + 1) % (2**32)
    evaluation_config = config.model_copy(update={'seed': eval_seed})
    evaluation = _paired(evaluation_config, baseline, chosen)
    return {'baseline': baseline.model_dump(mode='json'), 'recommended': winner['strategy'],
            'search_seed': config.seed, 'evaluation_seed': eval_seed, 'n_candidates': len(ranking),
            'ranking': ranking, 'evaluation': evaluation, 'explanation': explain(chosen, baseline, evaluation),
            'warning': 'Optimización frente al baseline dentro del modelo; no representa una probabilidad real de victoria.'}
