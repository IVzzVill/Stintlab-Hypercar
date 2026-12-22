"""Dashboard support functions independent of Streamlit."""
import json
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import compare

def run_comparison(payload: dict, base_url: str, timeout: float = 5) -> tuple[dict, str]:
    """Use the API; fall back only when the connection cannot be made."""
    request = Request(base_url.rstrip('/') + '/api/v1/compare', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.load(response), 'api'
    except HTTPError:
        raise
    except (URLError, ConnectionError, TimeoutError):
        result = compare(RaceConfig(**payload['config']), Strategy(**payload['strategy_a']), Strategy(**payload['strategy_b']))
        return result, 'local'

def results_summary(result: dict) -> dict:
    """Normalize API and local comparison summaries."""
    summary = result['summary']
    return summary.get('comparison', summary)

def common_laps(result: dict) -> list[int]:
    """Distances with observations for both strategies."""
    return sorted({r['laps'] for r in result['a']} & {r['laps'] for r in result['b']})


def comparison_diagnostics(result: dict, strategies: list[dict]) -> dict:
    """Summarize paired results without comparing finish times across lap counts."""
    a, b = result['a'], result['b']
    if not a or len(a) != len(b):
        raise ValueError('Expected nonempty paired results')
    rows = []
    for label, cars, strategy in zip(('A', 'B'), (a, b), strategies):
        pit_counts = [len(car['pits']) for car in cars]
        lift_s = [car['laps'] * strategy.get('lift_penalty_s_at_10pct', 1.8) * strategy.get('lift_fraction', 0) / 0.1 for car in cars]
        rows.append({'Estrategia': label, 'Paradas medias': sum(pit_counts)/len(cars), 'Mín. paradas': min(pit_counts), 'Máx. paradas': max(pit_counts), 'Tiempo medio lift (s)': sum(lift_s)/len(cars), 'Ahorro medio (MJ)': sum(car['energy_saved_mj'] for car in cars)/len(cars), 'Ahorro medio recarga (s)': sum(sum(p.get('refuel_time_saved_s', 0) for p in car['pits']) for car in cars)/len(cars), 'Con déficit': sum(car['deficit_mj'] > 0 for car in cars)})
    same = [(x,y) for x,y in zip(a,b) if x['laps']==y['laps']]
    return {'rows': rows, 'equal_pits': sum(len(x['pits']) == len(y['pits']) for x,y in zip(a,b)), 'a_fewer_pits': sum(len(x['pits']) < len(y['pits']) for x,y in zip(a,b)), 'b_fewer_pits': sum(len(y['pits']) < len(x['pits']) for x,y in zip(a,b)), 'equal_lap_deltas': [x['finish_s']-y['finish_s'] for x,y in same], 'lap_deltas': [x['laps']-y['laps'] for x,y in zip(a,b)]}


def sensitivity_grid(config: RaceConfig, baseline: Strategy, candidate: Strategy, lifts=(0., .02, .04, .06, .08, .10), sc_rates=(0., .04, .1, .25, .5)) -> dict:
    """Paired net wins of candidate versus baseline at each absolute SC rate.

    The baseline stays unchanged. Other candidate parameters remain fixed.
    SeedSequence scenarios are shared within each A/B comparison.
    """
    cells = []
    for rate in sc_rates:
        cfg = RaceConfig.model_validate({**config.model_dump(), 'sc_rate_per_hour': rate})
        row = []
        for lift in lifts:
            strategy = Strategy.model_validate({**candidate.model_dump(), 'lift_fraction': lift})
            summary = compare(cfg, baseline, strategy)['summary']
            row.append((summary['b_wins'] - summary['a_wins']) / cfg.n_simulations)
        cells.append(row)
    return {'lifts': list(lifts), 'sc_rates': list(sc_rates), 'net_win_fraction': cells,
            'config': config.model_dump(mode='json'), 'baseline': baseline.model_dump(mode='json'),
            'candidate': candidate.model_dump(mode='json')}

def build_report(kind: str, config: dict, strategies: dict, result: dict) -> dict:
    """Capture the exact effective configuration with report metadata."""
    cfg = RaceConfig.model_validate(config)
    strategies = {key: Strategy.model_validate(value).model_dump(mode='json') for key, value in strategies.items()}
    report = {'type': kind, 'config': cfg.model_dump(mode='json'), 'seed': cfg.seed,
              'strategies': strategies, 'result': result}
    if kind == 'comparison':
        report['summary'] = result['summary']
        report['metrics'] = comparison_diagnostics(result, [strategies['a'], strategies['b']])
    elif kind == 'optimization':
        report['summary'] = {'recommended': result['recommended'], 'search_seed': result['search_seed'],
                             'evaluation_seed': result['evaluation_seed'], 'n_candidates': result['n_candidates']}
        report['metrics'] = result['evaluation']
    else:
        raise ValueError('Unknown report kind')
    return report

def report_json(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)

def report_csv(report: dict) -> str:
    """Long-form UTF-8 CSV: config, strategies, summary and metrics.

    Compound values are JSON strings; prefix unsafe spreadsheet formula text.
    Full scenario data is included in the JSON download.
    """
    import csv
    from io import StringIO
    out = StringIO(newline='')
    writer = csv.writer(out)
    writer.writerow(['field', 'value'])
    def walk(prefix, value):
        if isinstance(value, dict):
            for key, item in value.items(): walk(f'{prefix}.{key}' if prefix else key, item)
        else:
            value = json.dumps(value, ensure_ascii=False, allow_nan=False) if isinstance(value, (list, tuple)) else value
            if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
                value = "'" + value
            writer.writerow([prefix, value])
    for key in ('type', 'seed', 'config', 'strategies', 'summary', 'metrics', 'metadata'):
        if key in report: walk(key, report[key])
    return out.getvalue()


def comparison_matrix(result: dict) -> list[dict]:
    """Scenario means and B-minus-A deltas, without cross-distance times."""
    a,b=result['a'],result['b']
    if not a or len(a)!=len(b): raise ValueError('Expected nonempty paired results')
    def avg(rows, fn): return sum(fn(r) for r in rows)/len(rows)
    metrics = [
        ('Vueltas', lambda r: r['laps']),
        ('Paradas', lambda r: len(r['pits'])),
        ('Déficit · MJ', lambda r: r['deficit_mj']),
        ('Ahorro recarga · s', lambda r: sum(p.get('refuel_time_saved_s',0) for p in r['pits'])),
    ]
    return [{'Métrica':label, 'A':avg(a,fn), 'B':avg(b,fn), 'B − A':avg(b,fn)-avg(a,fn)} for label,fn in metrics]

FUJI_NOTE = ("Fuji Speedway: longitud FIA WEC de 4,563 km y BoP Ferrari 499P de 893 MJ; "
             "ritmo y neutralizaciones ajustados de forma orientativa a #83 en 2025; límites de sectores, consumo y boxes siguen siendo estimaciones no calibradas.")

def display_kpis(result: dict) -> dict:
    """Compute pairwise metrics without comparing times at different distances."""
    from statistics import median
    summary = results_summary(result)
    a, b = result['a'], result['b']
    n = len(a)
    if not n or n != len(b): raise ValueError('Expected nonempty paired results')
    wa, wb = summary['a_wins'], summary['b_wins']
    leader = 'A' if wa > wb else 'B' if wb > wa else 'Empate'
    winning = max(wa, wb)
    deltas = [x['finish_s'] - y['finish_s'] for x, y in zip(a, b) if x['laps'] == y['laps']]
    savings = sum(sum(p.get('refuel_time_saved_s', 0) for p in car['pits']) for car in a + b) / (2*n)
    return {'leader': leader, 'net_wins': abs(wa-wb), 'win_rate': winning/n if leader != 'Empate' else None,
            'median_delta_s': median(deltas) if deltas else None, 'same_lap_count': len(deltas),
            'mean_refuel_saved_s': savings}
