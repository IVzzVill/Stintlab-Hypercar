"""Tests of paired optimization and explanatory metrics."""
import pytest
from src.engine.models import RaceConfig, Strategy
from src.engine.optimizer import _metrics, optimize, strategy_grid

def test_grid_covers_all_dimensions_and_baseline():
    baseline=Strategy()
    grid=strategy_grid(baseline)
    assert len(grid)==54 and grid[0]==baseline
    assert {s.lift_fraction for s in grid}=={0,.04}
    assert {s.tyre_max_stints for s in grid}=={1,2,3}
    assert {s.tyre_compound for s in grid}=={'soft','medium','hard'}
    assert {s.opportunistic_sc for s in grid}=={False,True}
    assert {s.sc_pit_threshold_fraction for s in grid if s.opportunistic_sc}=={.35,.6}
    custom=strategy_grid(baseline,lifts=(0,),stints=(2,),compounds=('medium',),thresholds=(None,.3,.7))
    assert {s.sc_pit_threshold_fraction for s in custom if s.opportunistic_sc}=={.3,.7}

def test_paired_metrics_correct_when_lap_counts_differ():
    result={'a':[{'laps':10,'finish_s':110,'pits':[1,2],'deficit_mj':0}, {'laps':9,'finish_s':100,'pits':[1],'deficit_mj':1}], 'b':[{'laps':10,'finish_s':108,'pits':[1],'deficit_mj':2,'energy_saved_mj':5}, {'laps':10,'finish_s':120,'pits':[1,2],'deficit_mj':0,'energy_saved_mj':7}], 'summary':{'a_wins':0,'b_wins':2,'ties':0}}
    m=_metrics(result)
    assert m['mean_lap_delta']==pytest.approx(.5)
    assert m['same_lap_count']==1 and m['same_lap_mean_delta_s']==pytest.approx(-2)
    assert m['deficit_rate']==.5 and m['baseline_deficit_rate']==.5
    assert m['mean_pit_delta']==0

def test_optimization_reproducible_and_holdout_separate():
    config=RaceConfig(duration_hours=6,n_simulations=3,seed=101,traffic_mean_s=0,pit_sigma_s=0,sc_rate_per_hour=0,fcy_rate_per_hour=0,slow_zone_rate_per_hour=0)
    baseline=Strategy(tyre_compound='soft')
    hard=Strategy(tyre_compound='hard')
    first=optimize(config,baseline,[hard])
    assert first==optimize(config,baseline,[hard])
    assert first['recommended']['tyre_compound']=='hard'
    assert first['evaluation_seed']!=first['search_seed']
    assert first['evaluation']['n']==3
    assert first['evaluation']['deficit_rate']==0
    assert 'déficit' in first['explanation'] and 'vueltas' in first['explanation']

def test_identical_baseline_is_exact_tie_even_with_pit_variance():
    config=RaceConfig(duration_hours=6,n_simulations=2,seed=33)
    result=optimize(config,Strategy(),[])
    assert result['n_candidates']==1
    assert result['evaluation']['ties']==2
    assert result['evaluation']['wins']==result['evaluation']['losses']==0
