"""Benchmark harness tests use a stub, not the expensive real workload."""
import pytest
from scripts import benchmark

def test_benchmark_repeats_fixed_workload_and_reports_median(monkeypatch):
    calls=[]
    def fake_simulate(config, strategy):
        calls.append((config.n_simulations, config.duration_hours, config.seed, config.weather_enabled))
        return {"results": [{}] * config.n_simulations}
    ticks=iter([0., 1., 10., 12., 20., 23., 30., 34., 40., 45.])
    monkeypatch.setattr(benchmark, 'simulate', fake_simulate)
    monkeypatch.setattr(benchmark.time, 'perf_counter', lambda: next(ticks))
    result=benchmark.benchmark(repetitions=5, seed=42, scenarios=2)
    assert calls == [(2, 24, 42, False)] * 5
    assert result['durations_s'] == [1, 2, 3, 4, 5]
    assert result['median_s'] == 3
    assert all(result[key] for key in ('cpu', 'os', 'python', 'numpy'))

def test_benchmark_rejects_fewer_than_five_repetitions():
    with pytest.raises(ValueError, match='five'): benchmark.benchmark(repetitions=4)
