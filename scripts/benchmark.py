"""Reproducible benchmark for single-strategy 1000-scenario 24h simulation."""
import argparse
import json
import os
import platform
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from src.engine.models import RaceConfig, Strategy
from src.engine.simulator import simulate

def cpu_name():
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    if sys.platform.startswith("linux"):
        try:
            for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or os.environ.get("PROCESSOR_IDENTIFIER", "unknown")

def benchmark(repetitions=5, seed=42, scenarios=1000):
    if repetitions < 5: raise ValueError("At least five repetitions are required")
    config = RaceConfig(duration_hours=24, n_simulations=scenarios, seed=seed)
    strategy = Strategy()
    print(f"CPU: {cpu_name()}\nOS: {platform.platform()}\nPython: {platform.python_version()}\nNumPy: {np.__version__}", flush=True)
    print(f"Workload: simulate(), {scenarios} scenarios x 24 h, seed {seed}, weather disabled, {repetitions} repeats", flush=True)
    durations = []
    for i in range(repetitions):
        start = time.perf_counter()
        result = simulate(config, strategy)
        duration = time.perf_counter() - start
        if len(result['results']) != scenarios: raise RuntimeError("Unexpected number of simulations")
        durations.append(duration)
        print(f"Run {i+1}/{repetitions}: {duration:.3f} s", flush=True)
    result = {'cpu': cpu_name(), 'os': platform.platform(), 'python': platform.python_version(), 'numpy': np.__version__,
              'workload': 'simulate', 'config': config.model_dump(mode='json'), 'strategy': strategy.model_dump(mode='json'),
              'repetitions': repetitions, 'durations_s': durations, 'median_s': statistics.median(durations)}
    print(f"Median: {result['median_s']:.3f} s", flush=True)
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repetitions', type=int, default=5)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--scenarios', type=int, default=1000)
    parser.add_argument('--output', type=Path, help='Optional JSON output path')
    args = parser.parse_args()
    result = benchmark(args.repetitions, args.seed, args.scenarios)
    if args.output: args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__": main()
