# StintLab Hypercar

StintLab Hypercar is an independent, non-commercial portfolio project. It is not affiliated with or endorsed by the FIA, WEC, any manufacturer, or any circuit.

**[Open the live dashboard](https://stintlab-hypercar.streamlit.app/)**

StintLab is an endurance racing strategy simulator for exploring tyre, energy and pit-stop decisions. It combines a Python simulation engine, a FastAPI service with SQLite history, and a Streamlit dashboard.

The model is a portfolio project and an engineering exploration tool. Its results depend on assumptions and are not official predictions or a complete FIA WEC regulatory check.

## Strategy analysis

A faster pace can require more energy and more frequent stops. Longer tyre stints can reduce service time while increasing degradation. StintLab compares two strategies in paired Monte Carlo scenarios, sharing weather and neutralisations between both cars. It reports laps, pit stops, energy deficits and timing differences at equal distance.

The local optimiser searches a grid of lift and coast, tyre compounds, stint lengths and opportunistic Safety Car stops. The selected policy is evaluated on a separate seed. The recommendation is relative to the baseline and search grid; it is not a global optimum or a prediction against a full field.

The dashboard includes comparison, optimisation, sensitivity and pit/weather views. Reports can be exported in JSON and CSV. A representative trace is one scenario, not a median trajectory.

![Strategy comparison](docs/dashboard-comparacion.png)

![Sensitivity heatmap](docs/dashboard-sensibilidad.png)

The sensitivity example uses ten scenarios per cell and is illustrative. Its colour represents net wins for B, not a real-world probability.

## Circuit profiles

| Profile | Default duration | Length | Ferrari 499P energy limit | Base lap / energy per lap / pit-lane loss |
|---|---:|---:|---:|---|
| Le Mans 2025 | 24 h | 13.6257 km | 896 MJ | 209 s / 68 MJ / 35 s |
| Spa 2025 | 6 h | 7.004 km | 897 MJ | 124.5 s / 36 MJ / 28 s |
| Fuji 2025 | 6 h | 4.563 km | 893 MJ | 91.5 s / 20 MJ / 25 s |

Published circuit lengths and Balance of Performance limits inform the profiles; energy consumption and net pit losses are assumptions. The custom scenario keeps the approximate geometry of Le Mans, Spa or Fuji while allowing changes to base pace, stint energy, consumption, pit-lane loss and temperature amplitude. It does not create a new circuit.

Spa's base pace and events were calibrated approximately against the Ferrari #51 in 2025. With 100 scenarios and seed 42, the simulated median was 153.5 laps versus 150 observed; this does not constitute out-of-sample validation. Fuji's pace and neutralisations were adjusted approximately against the Ferrari #83 in 2025; its sector limits, consumption and pit losses remain uncalibrated estimates.

Sources: [Spa circuit length](https://www.fiawec.com/en/race/totalenergies-6-hours-of-spa-francorchamps-2025), [Spa BoP](https://www.fia.com/sites/default/files/wec_2025_d24_hypercar_bop_05052025.pdf), [Le Mans BoP](https://api.fia.com/sites/default/files/wec_2025_d29_hypercar_bop_03062025.pdf), [Fuji circuit](https://www.fiawec.com/en/race/6-hours-of-fuji-2025), [Fuji BoP](https://www.fia.com/sites/default/files/wec_2025_d41_hypercar_bop_19092025.pdf).

## Getting started

Python 3.11 or later is required. From PowerShell in the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m streamlit run src/dashboard/app.py
```

Open the local address printed by Streamlit. Choose a circuit, configure strategies A and B, and run the comparison. The optimiser and sensitivity grid are available from the sidebar.

To enable API-backed history, start the API in another terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload
```

Interactive API documentation is available at http://127.0.0.1:8000/docs. The dashboard uses that address by default; `STINTLAB_API_URL` overrides it. If the API cannot be reached, comparisons run locally and are not saved. HTTP errors do not trigger the local fallback. Dashboard optimisation runs locally and is not saved to history.

## API and architecture

- `GET /health`: process availability; it does not test the database.
- `POST /api/v1/simulate`: simulate one strategy.
- `POST /api/v1/compare`: compare two strategies in shared scenarios.
- `GET /api/v1/history?limit=50&offset=0`: paginated history.

`DATABASE_URL` configures storage; the default is `sqlite:///./stintlab.db`. Requests persist configuration, seed, version and summary, not every trace. PostgreSQL has not been validated.

```text
src/engine/      Circuit profiles, physics, events, simulation and optimisation
src/api/         FastAPI, SQLAlchemy models and database sessions
src/dashboard/   Streamlit interface, charts and reports
scripts/         Historical analysis and benchmark scripts
data/            Validation inputs and results
tests/           Engine, API, dashboard and validation tests
```

## Validation and limitations

The Ferrari #83 completed **387 laps and 32 stops** at Le Mans 2025. Official lap records were extracted and checked for continuity, sector sums and cumulative times. Comparisons aligned with the observed laps and stops use future information and are diagnostic rather than independent predictions. Converting official pit-lane times into net losses also requires an assumption.

Historical raw timing and race-control data are not distributed with this repository. Tests use explicitly synthetic fixtures; historical scripts require separately obtained source data. The following reports provide concise source references and summaries:

- [Le Mans 2025 validation](VALIDACION_LE_MANS_2025.md) and [calibration](CALIBRACION_LE_MANS_2025.md).
- [Spa 2025 validation](VALIDACION_SPA_2025.md), [out-of-sample comparison](VALIDACION_SPA_FUERA_DE_MUESTRA.md) and [neutralisation diagnosis](DIAGNOSTICO_SPA_2024_2025.md).
- [Fuji 2025 validation](VALIDACION_FUJI_2025.md).

Energy is modelled virtually; public telemetry is insufficient to validate the Ferrari #83's assumed 68 MJ per green lap. Slow Zone boundaries are partly estimated at Le Mans and not spatially validated at Spa. Traffic, degradation, energy saving, pit procedures and neutralisations are simplified. The model does not represent a complete field, failures, drivers, actual positions or every FIA procedure. Model win rates are not real-world probabilities.

Optional weather uses a shared Markov chain with dry, damp and rain states. Wet tyre crossover penalties and rain-related event multipliers are illustrative and not meteorologically calibrated. A reactive strategy can change tyres based on observed track state and configured thresholds; it does not know future weather. Changes in track state are applied on the next lap, and the model does not simulate standing water or progressive drying.

Partial refuelling estimates remaining laps from time and base pace, then targets estimated consumption plus reserve, capped at capacity. Actual future laps and consumption are unknown. Reported savings compare refuelling time at the same stop against a full fill, not a complete counterfactual race. A historical replay may impose externally measured pit loss.

## Performance and deployment

A benchmark of one Le Mans strategy over 1,000 24-hour scenarios, with dry weather and seed 42, produced a median of **18.286 s** across five runs on an Intel Core i5-11400H, Windows 11, Python 3.14.2 and NumPy 2.5.5. Hardware, system load and configuration affect timings; this is not the cost of a paired comparison or optimisation. See `data/benchmark_v2.json`.

```powershell
.\.venv\Scripts\python.exe scripts\benchmark.py
```

The CI workflow runs pytest on Python 3.11 and 3.12 for pushes and pull requests. To run the dashboard in Docker:

```powershell
docker build -t stintlab-hypercar .
docker run --rm -p 127.0.0.1:8501:8501 stintlab-hypercar
```

Open http://localhost:8501. The container runs the dashboard only; configure `STINTLAB_API_URL` to use an accessible external API.

For Streamlit Community Cloud, connect a GitHub repository containing the project, choose `src/dashboard/app.py` as the entry point, select Python 3.12 and deploy. Without an external API the app runs locally without persistent history. See the [Streamlit dependency guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies). Cloud deployment has not been independently verified.

Further work includes weather calibration, measured energy and pit data, verified circuit geometry and additional out-of-sample race validation.

## License

The [MIT License](LICENSE) applies only to the project code. Third-party data and trademarks are not licensed under the project MIT License.

## Deployment security

The API has no authentication: run it on localhost only or place it behind an authenticated gateway before exposing it. Its history endpoint returns saved requests and results. The public Streamlit dashboard can consume substantial CPU; use platform access controls and resource limits where needed. Configure `STINTLAB_API_URL` only with a trusted endpoint and use HTTPS for remote connections. API input limits reduce, but do not eliminate, denial-of-service risks. Never commit `.streamlit/secrets.toml`, credentials or local databases.
