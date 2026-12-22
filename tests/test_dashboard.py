import json
from urllib.error import URLError, HTTPError
from unittest.mock import patch
import pytest
from src.dashboard.service import run_comparison, common_laps, results_summary

PAYLOAD = {'config': {'duration_hours': 6, 'n_simulations': 1, 'pit_sigma_s': 0, 'traffic_mean_s': 0}, 'strategy_a': {}, 'strategy_b': {}}

def test_local_fallback_and_representative():
    with patch('src.dashboard.service.urlopen', side_effect=URLError('offline')):
        result, mode = run_comparison(PAYLOAD, 'http://localhost')
    assert mode == 'local'
    assert results_summary(result)['ties'] == 1
    assert common_laps(result) == [result['a'][0]['laps']]
    trace = result['representative']['a']
    assert len(trace) == result['a'][0]['laps']
    assert trace[0]['lap'] == 1 and 'energy_mj' in trace[0]
    assert 'trace' not in result['a'][0]

def test_http_errors_do_not_trigger_fallback():
    error = HTTPError('http://localhost', 422, 'invalid', {}, None)
    with patch('src.dashboard.service.urlopen', side_effect=error), pytest.raises(HTTPError):
        run_comparison(PAYLOAD, 'http://localhost')

def test_api_response_is_used():
    from io import BytesIO
    body = {'summary': {'comparison': {'ties': 3}}}
    with patch('src.dashboard.service.urlopen', return_value=BytesIO(json.dumps(body).encode())):
        result, mode = run_comparison(PAYLOAD, 'http://localhost')
    assert mode == 'api' and results_summary(result)['ties'] == 3


def test_comparison_diagnostics_counts_paired_results():
    from src.dashboard.service import comparison_diagnostics
    def car(laps, finish, pits, saved=0):
        return {'laps': laps, 'finish_s': finish, 'pits': [{}]*pits, 'energy_saved_mj': saved, 'deficit_mj': 0}
    result = {'a': [car(10, 100, 1), car(11, 110, 2)], 'b': [car(10, 102, 1), car(10, 108, 1)]}
    metrics = comparison_diagnostics(result, [{'lift_fraction': 0}, {'lift_fraction': .04}])
    assert metrics['equal_pits'] == 1 and metrics['b_fewer_pits'] == 1
    assert metrics['equal_lap_deltas'] == [-2]
    assert metrics['lap_deltas'] == [0, 1]
    assert metrics['rows'][1]['Mean lift time (s)'] == pytest.approx(7.2)


def test_dashboard_custom_profile_exposes_track_conditions():
    pytest.importorskip('streamlit')
    pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'),default_timeout=30).run()
    assert not app.exception
    app.selectbox[0].select('Custom scenario').run()
    assert not app.exception
    labels={item.label for item in app.number_input}
    assert {'Base lap time (s/lap)','Maximum stint energy (MJ)','Green-flag consumption (MJ/lap)','Pit lane loss (s)'} <= labels
    assert any('approximate Le Mans geometry' in item.value for item in app.caption)


def test_dashboard_custom_profile_runs_with_editable_conditions(monkeypatch):
    pytest.importorskip('streamlit')
    pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('STINTLAB_API_URL','http://127.0.0.1:1')
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'),default_timeout=60).run()
    app.selectbox[0].select('Custom scenario').run()
    next(x for x in app.number_input if x.label=='Base lap time (s/lap)').set_value(220.0)
    app.button[0].click().run(timeout=60)
    assert not app.exception
    saved=app.session_state['comparison']
    assert saved[1]=='local' and saved[2]['config']['base_lap_s']==220.0
    assert saved[3]=='Custom scenario'


def test_dashboard_optimization_renders_recommendation(monkeypatch):
    pytest.importorskip('streamlit')
    pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'),default_timeout=90).run()
    next(x for x in app.selectbox if x.label=='Duration (hours)').select(6)
    next(x for x in app.slider if x.label=='Scenarios per optimisation phase').set_value(10)
    next(x for x in app.button if x.label=='Find strategy').click().run(timeout=90)
    assert not app.exception
    result,_=app.session_state['optimization']
    assert result['n_candidates']==54 and result['evaluation']['n']==10
    assert 'Recommendation:' in result['explanation']


def test_dashboard_spa_profile_uses_spa_parameters(monkeypatch):
    pytest.importorskip('streamlit');pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('STINTLAB_API_URL','http://127.0.0.1:1')
    app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'),default_timeout=60).run()
    app.selectbox[0].select('Spa 2025 · reference').run()
    assert not app.exception
    assert next(x for x in app.selectbox if x.label=='Duration (hours)').value==6
    next(x for x in app.button if x.label=='Compare strategies').click().run(timeout=60)
    assert not app.exception
    saved=app.session_state['comparison']
    assert saved[2]['config']['circuit_id']=='spa_2025'
    assert saved[2]['config']['stint_energy_limit_mj']==897
    assert saved[2]['config']['base_lap_s']==124.5
    assert saved[2]['config']['sc_rate_per_hour']==0.5


def test_sensitivity_uses_fixed_baseline_and_paired_scenarios(monkeypatch):
    from src.dashboard import service
    from src.engine.models import RaceConfig, Strategy
    calls = []
    def fake_compare(cfg, a, b):
        calls.append((cfg.seed, cfg.sc_rate_per_hour, a.lift_fraction, b.lift_fraction))
        return {'summary': {'a_wins': 1, 'b_wins': 3, 'ties': 0}}
    monkeypatch.setattr(service, 'compare', fake_compare)
    cfg = RaceConfig(n_simulations=4, seed=17)
    grid = service.sensitivity_grid(cfg, Strategy(), Strategy(), lifts=(0., .1), sc_rates=(0., .5))
    assert grid['net_win_fraction'] == [[.5, .5], [.5, .5]]
    assert calls == [(17, 0., 0., 0.), (17, 0., 0., .1), (17, .5, 0., 0.), (17, .5, 0., .1)]
    assert cfg.sc_rate_per_hour == .04

def test_reports_include_effective_config_and_roundtrip_csv():
    import csv
    import io
    from src.dashboard.service import build_report, report_json, report_csv
    with patch('src.dashboard.service.urlopen', side_effect=URLError('offline')):
        result, _ = run_comparison(PAYLOAD, 'http://localhost')
    report = build_report('comparison', PAYLOAD['config'], {'a': {}, 'b': {}}, result)
    decoded = json.loads(report_json(report))
    assert decoded['seed'] == 42 and decoded['config']['weather_enabled'] is False
    assert decoded['strategies']['a']['tyre_compound'] == 'medium'
    assert decoded['summary']['ties'] == 1 and decoded['result']['a'][0]['laps'] > 0
    rows = dict((row['field'], row['value']) for row in csv.DictReader(io.StringIO(report_csv(report))))
    assert rows['seed'] == '42' and rows['summary.ties'] == '1'
    assert rows['config.duration_hours'] == '6' and rows['strategies.a.tyre_compound'] == 'medium'

def test_optimization_report_has_search_and_evaluation_seeds():
    from src.dashboard.service import build_report, report_csv
    result = {'baseline': {}, 'recommended': {}, 'search_seed': 42, 'evaluation_seed': 99, 'n_candidates': 2, 'evaluation': {'wins': 1, 'deficit_rate': .5}}
    report = build_report('optimization', {'n_simulations': 1}, {'baseline': {}, 'recommended': {}}, result)
    assert report['summary']['evaluation_seed'] == 99
    assert 'metrics.deficit_rate,0.5' in report_csv(report)


def test_dashboard_sensitivity_renders_and_warns(monkeypatch):
    pytest.importorskip('streamlit'); pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    def fake_grid(cfg, baseline, candidate):
        return {'lifts': [0., .1], 'sc_rates': [0., .5], 'net_win_fraction': [[0., .5], [-.5, 0.]],
                'config': cfg.model_dump(), 'baseline': baseline.model_dump(), 'candidate': candidate.model_dump()}
    monkeypatch.setattr('src.dashboard.service.sensitivity_grid', fake_grid)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'), default_timeout=30).run()
    next(x for x in app.button if x.label == 'Calculate sensitivity').click().run()
    assert not app.exception
    assert app.session_state['sensitivity']['net_win_fraction'][0][1] == .5
    assert any('10 scenarios per cell' in item.value for item in app.warning)

def test_csv_escapes_spreadsheet_formula():
    import csv
    import io
    from src.dashboard.service import report_csv
    report = {'type': '=unsafe', 'seed': 42, 'config': {}, 'strategies': {}, 'summary': {}, 'metrics': {}}
    rows = list(csv.DictReader(io.StringIO(report_csv(report))))
    assert rows[0]['value'] == "'=unsafe"


def test_dashboard_configures_fixed_and_reactive_policies(monkeypatch):
    pytest.importorskip('streamlit'); pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('STINTLAB_API_URL', 'http://127.0.0.1:1')
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'), default_timeout=60).run()
    next(x for x in app.selectbox if x.label == 'Duration (hours)').select(6).run()
    next(x for x in app.checkbox if x.label.startswith('Changing weather')).check().run()
    reactive = [x for x in app.checkbox if x.label == 'Weather-reactive tyre changes']
    reactive[1].check().run()
    next(x for x in app.button if x.label == 'Compare strategies').click().run(timeout=60)
    assert not app.exception
    payload = app.session_state['comparison'][2]
    assert payload['config']['weather_enabled']
    assert not payload['strategy_a']['weather_reactive']
    assert payload['strategy_b']['weather_reactive']


def test_refuel_savings_exposed_in_diagnostics_and_reports():
    from src.dashboard.service import comparison_diagnostics, build_report, report_csv, report_json
    car = {'laps': 5, 'finish_s': 1000, 'pits': [{'refuel_time_saved_s': 12.5}], 'energy_saved_mj': 0, 'deficit_mj': 0}
    result = {'a': [car], 'b': [car], 'summary': {'a_wins': 0, 'b_wins': 0, 'ties': 1}}
    diag = comparison_diagnostics(result, [{}, {}])
    assert diag['rows'][0]['Mean refuelling saving (s)'] == 12.5
    report = build_report('comparison', {'n_simulations': 1}, {'a': {}, 'b': {}}, result)
    assert 'Mean refuelling saving (s)' in report_csv(report)
    assert json.loads(report_json(report))['result']['a'][0]['pits'][0]['refuel_time_saved_s'] == 12.5


def test_pitwall_kpis_use_paired_equal_laps_and_refuel_mean():
    from src.dashboard.service import display_kpis
    def car(laps, finish, saved):
        return {'laps': laps, 'finish_s': finish, 'pits': [{'refuel_time_saved_s': saved}]}
    result = {'summary': {'a_wins': 1, 'b_wins': 1, 'ties': 0},
              'a': [car(10, 100, 4), car(11, 110, 0)],
              'b': [car(10, 102, 8), car(10, 90, 0)]}
    kpi = display_kpis(result)
    assert kpi['leader'] == 'Tie' and kpi['win_rate'] is None
    assert kpi['median_delta_s'] == -2 and kpi['same_lap_count'] == 1
    assert kpi['mean_refuel_saved_s'] == 3
    result['b'][0]['laps'] = 9
    assert display_kpis(result)['median_delta_s'] is None

def test_fuji_selector_uses_its_own_unvalidated_profile(monkeypatch):
    pytest.importorskip('streamlit'); pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('STINTLAB_API_URL', 'http://127.0.0.1:1')
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'), default_timeout=60).run()
    app.selectbox[0].select('Fuji 2025 · estimate').run()
    assert any('uncalibrated' in item.value and 'Fuji' in item.value for item in app.warning)
    next(x for x in app.button if x.label == 'Compare strategies').click().run(timeout=60)
    assert not app.exception
    saved = app.session_state['comparison']
    assert saved[2]['config']['circuit_id'] == 'fuji_2025'
    assert saved[2]['config']['base_lap_s'] == 91.5
    assert 'uncalibrated' in saved[4]['note'] and 'Fuji' in saved[4]['note']
    assert {x.label for x in app.tabs} == {'A/B comparison', 'Optimiser', 'Sensitivity', 'Pit stops / Weather'}

def test_csv_keeps_illustrative_track_metadata():
    from src.dashboard.service import report_csv
    report = {'type':'comparison', 'seed':42, 'config':{}, 'strategies':{}, 'summary':{}, 'metrics':{}, 'metadata':{'track':'Fuji 2025 · estimate', 'note':'Parámetros estimados'}}
    exported = report_csv(report)
    assert 'metadata.track,Fuji 2025 · estimate' in exported
    assert 'metadata.note,Parámetros estimados' in exported


def test_custom_profile_offers_fuji_geometry():
    pytest.importorskip('streamlit'); pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'), default_timeout=30).run()
    app.selectbox[0].select('Custom scenario').run()
    next(x for x in app.selectbox if x.label == 'Reference geometry').select('Fuji 2025 · estimate').run()
    assert not app.exception
    assert any('Fuji' in item.value and 'uncalibrated' in item.value for item in app.warning)
    assert next(x for x in app.number_input if x.label == 'Base lap time (s/lap)').value == 91.5


def test_comparison_matrix_uses_scenario_means_without_time_mismatch():
    from src.dashboard.service import comparison_matrix
    def car(laps, deficit, saved):
        return {'laps': laps, 'deficit_mj': deficit, 'pits': [{'refuel_time_saved_s': saved}]}
    rows = comparison_matrix({'a':[car(10,0,4), car(11,2,6)], 'b':[car(11,0,2),car(11,0,0)]})
    by_name = {row['Metric']:row for row in rows}
    assert by_name['Laps']['B − A'] == pytest.approx(.5)
    assert by_name['Deficit · MJ']['B − A'] == pytest.approx(-1)
    assert by_name['Refuelling saving · s']['A'] == pytest.approx(5)
    assert by_name['Refuelling saving · s']['B − A'] == pytest.approx(-4)

def test_dashboard_selector_contains_only_wec_profiles():
    pytest.importorskip('streamlit'); pytest.importorskip('plotly')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'src'/'dashboard'/'app.py'),default_timeout=30).run()
    choices = app.selectbox[0].options
    assert any('Le Mans' in x for x in choices) and any('Spa' in x for x in choices) and any('Fuji' in x for x in choices)
    assert not any('Nürburgring' in x for x in choices)
    assert not app.exception


def test_dashboard_error_does_not_expose_exception(monkeypatch):
    pytest.importorskip('streamlit')
    from pathlib import Path
    from streamlit.testing.v1 import AppTest

    def fail(*args, **kwargs):
        raise RuntimeError('sensitive-internal-detail')

    monkeypatch.setattr('src.dashboard.service.run_comparison', fail)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'src/dashboard/app.py'), default_timeout=30).run()
    next(button for button in app.button if button.label == 'Compare strategies').click().run()
    assert not app.exception
    assert any('Could not complete the request' in item.value for item in app.error)
    assert all('sensitive-internal-detail' not in item.value for item in app.error)
