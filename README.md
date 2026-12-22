# StintLab Hypercar

Simulador de ingeniería de estrategia para carreras de resistencia: compara políticas de neumáticos, energía y paradas en escenarios Monte Carlo y explica sus compromisos. Incluye un motor Python, una API FastAPI con historial SQLite y un dashboard Streamlit.

> Proyecto de portafolio y herramienta de exploración. Los parámetros incluyen hipótesis; los resultados no son predicciones oficiales ni verifican el reglamento completo del FIA WEC.

## Qué hace el proyecto

StintLab es una herramienta de análisis de estrategia para carreras de resistencia Hypercar. Modela una carrera por tiempo y compara dos políticas bajo los mismos escenarios aleatorios. Permite estudiar cómo cambian el ritmo, las vueltas completadas, las paradas y el balance de energía al modificar el compuesto, la duración de los stints, el lift and coast y la respuesta a las neutralizaciones o al clima.

El dashboard presenta la comparación, una búsqueda de estrategias, un mapa de sensibilidad y el detalle de un escenario representativo. Los resultados pueden exportarse en JSON y CSV. La API permite ejecutar simulaciones y guardar resúmenes en SQLite; el dashboard también funciona de forma local sin guardar historial cuando la API no está disponible.

Los resultados sirven para explorar las consecuencias de los supuestos del modelo, no para predecir una carrera ni sustituir la telemetría o las decisiones de un equipo.

## Problema de ingeniería

Un coche puede ganar ritmo gastando más energía, pero necesitar paradas más frecuentes. Conservar neumáticos reduce cambios en boxes, aunque puede empeorar el ritmo. El tráfico y las neutralizaciones cambian el valor de estas decisiones. StintLab permite comparar dos políticas en escenarios compartidos y ensayar una búsqueda sistemática frente a un baseline.

## Funciones

- Simulación por tiempo y sectores, depósito virtual, degradación, recargas y eventos estocásticos.
- Comparación A/B con eventos compartidos y diferencias de tiempo condicionadas a igual número de vueltas.
- Optimizador local: cuadrícula de lift and coast, compuesto, stints y parada oportunista. La búsqueda usa escenarios pareados y evalúa la recomendación con una semilla distinta. Maximiza victorias netas frente al baseline; no resuelve un óptimo global ni simula toda la parrilla.
- API para ejecutar y guardar resultados resumidos; dashboard con modo local si la API no está disponible. Los errores HTTP no se ocultan con fallback.
- Perfiles de Le Mans, Spa y Fuji; escenario personalizado con geometría de referencia y parámetros editables. Semillas reproducibles.
- Clima opcional: cadena de Markov compartida entre A/B y compuesto wet; coeficientes ilustrativos, sin calibración meteorológica.

## Perfiles de circuito

| Perfil | Duración inicial | Longitud | Límite virtual 499P | Ritmo base / consumo / pit loss |
|---|---:|---:|---:|---|
| Le Mans 2025 | 24 h | 13,6257 km | 896 MJ | 209 s / 68 MJ por vuelta / 35 s |
| Spa 2025 | 6 h | 7,004 km | 897 MJ | 124,5 s / 36 MJ por vuelta / 28 s |
| Fuji 2025 | 6 h | 4,563 km | 893 MJ | 91,5 s / 20 MJ por vuelta / 25 s (hipótesis) |

El **escenario personalizado** parte de la geometría aproximada de Le Mans, Spa o Fuji. Permite cambiar el ritmo base, el límite de energía por stint, el consumo en verde, la pérdida de pit lane y la amplitud térmica. También se pueden ajustar la duración, la frecuencia de Safety Car y las estrategias. No crea una geometría nueva ni convierte el resultado en una validación de otro circuito.

Longitudes y límites BoP se basan en fuentes FIA; los consumos y pérdidas de pit son hipótesis. Spa usa una calibración orientativa con el Ferrari #51 y el replay de 2025: el ritmo base se ajustó a la mediana observada en verde y las tasas de eventos describen esa única carrera. En 100 escenarios con semilla 42, la mediana es de 153,5 vueltas frente a las 150 reales; esto no valida el modelo fuera de muestra. La cronología histórica muestra errores relevantes vuelta a vuelta. Sectores, energía y procedimientos de neutralización y pit siguen siendo aproximaciones. Véanse [VALIDACION_SPA_2025.md](VALIDACION_SPA_2025.md) el [contraste fuera de muestra y pits oficiales](VALIDACION_SPA_FUERA_DE_MUESTRA.md) y el [diagnóstico de neutralizaciones](DIAGNOSTICO_SPA_2024_2025.md).

Fuentes: [longitud Spa, FIA WEC](https://www.fiawec.com/en/race/totalenergies-6-hours-of-spa-francorchamps-2025), [BoP Spa 2025, FIA](https://www.fia.com/sites/default/files/wec_2025_d24_hypercar_bop_05052025.pdf), [clasificación Spa 2025, FIA](https://www.fia.com/events/world-endurance-championship/season-2025/totalenergies-6-hours-spa-francorchamps/race), [BoP Le Mans 2025, FIA](https://api.fia.com/sites/default/files/wec_2025_d29_hypercar_bop_03062025.pdf).

## Instalación y ejecución rápida

Requiere Python 3.11 o posterior. Desde PowerShell, en la carpeta del proyecto:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[test]'
.\.venv\Scripts\python.exe -m pytest
```

Si `py` no está disponible, sustituye la primera línea por la ruta de tu ejecutable Python, seguida de `-m venv .venv`.

Para iniciar el dashboard:

```powershell
.\.venv\Scripts\python.exe -m streamlit run src/dashboard/app.py
```

Abre la dirección local que muestra Streamlit. Selecciona **Le Mans 2025**, **Spa 2025** o **Fuji 2025**, configura A y B y pulsa **Comparar estrategias**. Para explorar la cuadrícula frente a A, pulsa **Buscar estrategia**. El escenario personalizado permite escoger la geometría aproximada de Le Mans, Spa o Fuji.

En otra terminal, opcionalmente inicia la API y el historial:

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload
```

La documentación interactiva está en `http://127.0.0.1:8000/docs`. El dashboard usa la API en `http://127.0.0.1:8000` por defecto; `STINTLAB_API_URL` permite cambiarla. Sin conexión ejecuta el motor localmente y avisa que los resultados no se guardan. La optimización del dashboard se ejecuta localmente y no se guarda en historial.

## Dashboard

Comparación de estrategias en Le Mans, con los indicadores principales y la trayectoria de un escenario representativo:

![Comparación de estrategias A/B](docs/dashboard-comparacion.png)

Mapa de sensibilidad al lift and coast y la frecuencia de Safety Car. La captura utiliza 10 escenarios por celda, por lo que sus resultados son ilustrativos:

![Mapa de sensibilidad](docs/dashboard-sensibilidad.png)

## API

- `GET /health`: disponibilidad del proceso, no prueba de base de datos.
- `POST /api/v1/simulate`: simulación individual.
- `POST /api/v1/compare`: estrategias A y B bajo escenarios compartidos.
- `GET /api/v1/history?limit=50&offset=0`: historial paginado.

Ejemplo de solicitud para Spa:

```powershell
$body = @{ config = @{ circuit_id = 'spa_2025'; n_simulations = 10; seed = 42 }; strategy = @{} } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/simulate' -ContentType 'application/json' -Body $body
```

Los valores explícitos de `config` sustituyen los predeterminados del perfil. `DATABASE_URL` configura la base de datos; por defecto se usa `sqlite:///./stintlab.db`. PostgreSQL no se presenta como probado.

## Arquitectura

```text
src/engine/      Perfiles, física, eventos, simulación, métricas y optimizador
src/api/         FastAPI, modelos SQLAlchemy y sesiones SQLite
src/dashboard/   Streamlit, gráficas y conexión/fallback
scripts/         Extracción y análisis histórico reproducibles
data/            Datos y resultados de validación
tests/           Pruebas del motor, circuitos, optimizador, API y dashboard
```

El motor permanece separado de HTTP y Streamlit. Cada solicitud de API guarda parámetros, semilla, versión y resumen; no guarda todas las trazas. El dashboard muestra un escenario representativo, no la trayectoria promedio de todos los escenarios.

## Caso de validación: Ferrari #83, Le Mans 2025

El Ferrari #83 completó **387 vueltas y 32 paradas** en 2025. Se extrajeron 387 registros del informe oficial y se verificaron continuidad, suma de sectores y acumulados. La comparación condicionada a vueltas y paradas reales sirve para diagnosticar el modelo; utiliza información futura, de modo que no es una predicción independiente. Las duraciones de pit lane oficiales requieren una hipótesis para obtener la pérdida neta. Los resultados detallados, fuentes y scripts están en [VALIDACION_LE_MANS_2025.md](VALIDACION_LE_MANS_2025.md).

## Supuestos y próximas mejoras

- Energía virtual y consumo por vuelta son aproximaciones; no hay telemetría pública suficiente para validar el perfil de 68 MJ del #83. El reglamento mide energía entre pit-out y pit-in, que el motor simplifica.
- Slow Zones de Le Mans usan límites parcialmente estimados; en Spa no hay mapeo espacial validado. Los procedimientos de neutralización, boxes y agrupamiento son simplificados.
- El desgaste, tráfico, ahorro energético y ruido son hipótesis. No se representan averías, pilotos, posiciones reales, una parrilla completa ni todos los procedimientos FIA.
- El resultado del optimizador depende de su cuadrícula y baseline; la evaluación separada reduce el ajuste a los escenarios de búsqueda, pero no valida el modelo. Las probabilidades son internas a la simulación.
- Próximas mejoras: calibración meteorológica y evolución física de pista; más circuitos con geometría verificada; validación en carreras fuera de muestra; cronometraje de pit y energía observados; mejoras de rendimiento y presentación.
- El benchmark documentado corresponde a un equipo y una carga concretos; no es una garantía de tiempo para otros equipos o configuraciones.




## Clima y neumáticos

Activa **Clima cambiante** en el dashboard y selecciona estado inicial y compuestos. La API admite `weather_enabled`, `weather_initial` (`dry`, `damp`, `rain`), `weather_interval_s`, `weather_transition` (filas y columnas en ese orden, cada fila suma 1), y `rain_sc_multiplier`, `rain_fcy_multiplier`, `rain_vsc_multiplier`. La VSC es condicional a SC y su probabilidad se limita a 1. La semilla de clima deriva del escenario sin alterar el flujo seco; las dos estrategias comparten clima y eventos.

La pista se evalúa al inicio de cada vuelta después de boxes; un cambio a mitad de vuelta se aplica a partir de la siguiente. La política fija conserva el compuesto. La política reactiva opcional cambia mediante una parada cuando detecta lluvia y estima más del mínimo configurado de vueltas; vuelve al slick inicial tras el tiempo configurado en seco. Si comenzó en wet, usa medium por defecto o el slick alternativo configurado en la API. No se simulan charcos, adherencia física, accidentes ni secado progresivo. Las penalizaciones de pista/compuesto y multiplicadores de lluvia son supuestos ilustrativos no calibrados. El clima está desactivado por defecto, de modo que se conservan los escenarios secos.


## Sensibilidad y exportación

En el panel selecciona **Calcular sensibilidad**. Cada celda compara la estrategia B frente a A con el mismo conjunto de escenarios: cambia el lift de B y la tasa absoluta de Safety Car en eventos/hora. El color es `(victorias B − victorias A) / escenarios`, no una diferencia de segundos ni una probabilidad real. A y los demás parámetros de B permanecen fijos. La cuadrícula usa la semilla indicada y puede tardar; con pocos escenarios hay alta incertidumbre.

Los botones de comparación y optimización descargan JSON con resultado completo, parámetros efectivos y semillas. El CSV es un informe tabular de campos y valores con configuración, estrategias, resumen y métricas; para las trayectorias y resultados individuales usa JSON. La optimización exporta la semilla de búsqueda y la de evaluación. Los datos son ilustrativos y las simulaciones locales no se guardan en la API.

El workflow `.github/workflows/ci.yml` ejecuta las pruebas con Python 3.11 y 3.12 en cada push y pull request cuando el proyecto esté alojado en GitHub.


### Política reactiva de neumáticos

En el dashboard activa el clima y marca **Cambio reactivo por clima** en una estrategia; deja la otra fija para compararlas con escenarios compartidos. Configura el mínimo de vueltas estimadas antes de montar wet y los minutos en seco antes de volver a slicks. Los cambios aparecen en el detalle del escenario representativo y en el reporte.

La decisión usa únicamente el estado en el cruce de meta y el tiempo seco transcurrido, sin conocer el clima futuro. Las vueltas restantes son una estimación conservadora basada en tiempo restante y ritmo base, no una predicción exacta ni la bandera común A/B. Un cambio provoca una parada con los costes habituales de pit, cambio y recarga; puede coincidir con una parada ya necesaria y respeta el cierre simulado bajo SC. No hay parada antes de la primera vuelta. Durante una parada histórica forzada, el replay solo cambia de compuesto en las paradas de su calendario. La condición y tiempos reales aún no están calibrados. En API, los campos de `Strategy` son `weather_reactive`, `weather_min_laps`, `weather_dry_stable_s` y `weather_slick_compound`.


## Recarga parcial al final

En cada parada, el motor calcula una previsión conservadora de vueltas restantes como `ceil(tiempo restante / ritmo base)` y un objetivo energético `min(capacidad, vueltas estimadas × consumo verde con lift + reserva)`. Si el objetivo es menor que la capacidad, recarga solo hasta ese objetivo; si la energía ya disponible es suficiente no añade carga. La energía negativa se repone antes de alcanzar el objetivo. Si el objetivo alcanza la capacidad, se usa el repostaje completo normal. En un replay histórico con número de vueltas conocido se usa ese número.

El cálculo de MJ y tiempo de recarga es exacto **para los supuestos del modelo**, pero el número de vueltas reales de una carrera por tiempo y el consumo futuro no son conocidos. El objetivo es conservador, no una carga exacta de la carrera futura; neutralizaciones, tráfico, servicio de boxes y bandera común pueden reducir las vueltas efectivamente necesarias. No se garantiza que otras simplificaciones del modelo no produzcan un déficit.

Cada parada registra `estimated_laps_left`, `target_mj`, `refill_mj`, `refill_s`, `full_refill_s` y `refuel_time_saved_s`. El ahorro es la diferencia entre tiempos de carga para esa misma parada, con la misma energía inicial y tasa lineal; no es una simulación contrafactual completa de la carrera y se informa como cero cuando un replay impone una pérdida de boxes externa. La API resume el ahorro medio; el dashboard y sus informes muestran el promedio y el detalle de la última parada del escenario representativo.


## Benchmark de rendimiento

Medición real: **1000 escenarios de 24 h**, una estrategia (`simulate`), perfil Le Mans por defecto, clima desactivado y semilla 42. Se realizaron cinco corridas consecutivas: **18,286; 18,357; 17,817; 17,242; 19,054 s**. Mediana: **18,286 s**. Equipo: Intel Core i5-11400H a 2,70 GHz, Windows 11 (10.0.26300), Python 3.14.2 y NumPy 2.5.5. La duración varía según hardware, carga del equipo, versión y configuración; no representa el coste de comparar dos estrategias ni de optimizar. Resultados y configuración completos: `data/benchmark_v2.json`.

Para repetir las cinco corridas desde la raíz:

```powershell
.\.venv\Scripts\python.exe scripts\benchmark.py
```

Para guardar el resultado, añade `--output data\benchmark_local.json`. Opcionalmente se pueden configurar `--seed`, `--scenarios` y `--repetitions` (mínimo cinco).

## Ejecutar con Docker

Con Docker instalado, desde la raíz del proyecto:

```powershell
docker build -t stintlab-hypercar .
docker run --rm -p 8501:8501 stintlab-hypercar
```

Abre `http://localhost:8501`. La imagen ejecuta solo el dashboard; si no hay una API accesible, el cálculo se realiza en modo local y no se guarda historial. Para conectar una API accesible desde el contenedor configura `STINTLAB_API_URL` mediante `docker run -e`. Véase la [guía oficial de Docker para Streamlit](https://docs.streamlit.io/deploy/tutorials/docker).

## Streamlit Community Cloud

1. Sube el proyecto completo a un repositorio de GitHub al que tengas acceso. Incluye `src/`, `pyproject.toml` y el `requirements.txt` de la raíz; no subas `.venv`, bases de datos ni archivos privados.
2. Conecta GitHub a [Streamlit Community Cloud](https://streamlit.io/cloud) y selecciona **Create app** o **New app**.
3. Selecciona repositorio y rama, y usa `src/dashboard/app.py` como archivo principal. En opciones avanzadas elige Python 3.12 y despliega.
4. Si no configuras una API externa, el dashboard usa el motor local del servicio y no guarda historial. La publicación puede tardar mientras se instalan las dependencias.

Consulta la [documentación de dependencias](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) y [organización de archivos](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization). Esta guía no constituye una prueba de despliegue en la nube.


## Dashboard pit-wall

La interfaz organiza comparación A/B, optimización, sensibilidad y detalle de paradas/clima en pestañas. Los KPIs superiores muestran liderazgo por victorias, victorias netas, mediana del delta entre coches solo cuando completan las mismas vueltas, y ahorro medio de recarga. Los reportes conservan el perfil seleccionado y sus advertencias.

**Fuji Speedway** acogió las [6 Horas del WEC 2025](https://www.fiawec.com/en/race/6-hours-of-fuji-2025) y tiene longitud oficial de 4,563 km. El [BoP FIA](https://www.fia.com/sites/default/files/wec_2025_d41_hypercar_bop_19092025.pdf) fija 893 MJ para el Ferrari 499P. El ritmo y los eventos se ajustaron de forma orientativa usando el Ferrari #83 en 2025; el consumo de 20 MJ/vuelta es una hipótesis coherente con sus stints, no telemetría. Los límites físicos de sectores y las pérdidas netas de boxes siguen estimados. Véase [VALIDACION_FUJI_2025.md](VALIDACION_FUJI_2025.md).

## Licencia

La licencia del proyecto todavía no se ha definido.
