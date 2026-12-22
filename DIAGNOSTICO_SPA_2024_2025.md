# Diagnóstico de Spa 2024 y 2025

## Qué explica la diferencia

El modelo utilizado era el perfil del Ferrari #51 de Spa 2025 aplicado a 2024. En las 64 vueltas anteriores a la interrupción, filtradas como verdes tanto en el replay como en la simulación, el modelo fue **3,682 s/vuelta más rápido** en promedio. La selección no elimina todo el tráfico ni las amarillas locales. La mejor vuelta oficial #51 fue 2:07,189 en 2024 y 2:03,799 en 2025: son observaciones de carreras distintas, no una medición directa de la causa. El [BoP FIA de Spa 2024](https://www.fia.com/sites/default/files/wec_2024_d37_hypercar_bop_07052024.pdf#page=2) asignaba al Ferrari 1053 kg, 506 kW y 905 MJ; el [BoP 2025](https://www.fia.com/sites/default/files/wec_2025_d24_hypercar_bop_05052025.pdf) es distinto. Reglajes, neumáticos, tráfico, condiciones, evolución y BoP pueden contribuir; estos datos no identifican la contribución de cada uno. No se ajustó el ritmo 2025 a la muestra de evaluación 2024.

## Neutralizaciones

La [aclaración deportiva FIA WEC 2024](https://www.fia.com/sites/default/files/wec_2024_d35_all_sporting_clarifications_amended_07052024.pdf#page=9) describe VSC a 80 km/h, seguida de Safety Car, con boxes abiertos durante VSC. FCY y VSC son procedimientos diferentes aunque el modelo use para ambas la misma aproximación de velocidad y energía.

El generador de Spa ahora crea SC a una tasa de 3/6 h, con probabilidad 2/3 de VSC inmediatamente anterior y duración media aproximada 690 s; crea FCY con tasa 3/6 h y duración 80,2 s. Se basan en **una carrera**, Spa 2025: son aproximaciones de ejemplo, no probabilidades universales. Se mantienen la prioridad SC > VSC > FCY > Slow Zone y los eventos solapados. La VSC se trunca al principio si es necesario; no se representa el agrupamiento, adelantamientos, procedimientos completos de apertura de boxes ni la dependencia real de incidentes. Le Mans conserva sus valores anteriores y no genera VSC por defecto.

El ritmo de un SC es incierto. Excluyendo paradas adyacentes y seleccionando vueltas completamente incluidas en los intervalos del replay, encontramos 8 vueltas de SC en 2024 con mediana **297,623 s**, y 6 en 2025 con mediana **291,818 s**. Estas muestras pequeñas pueden contener imprecisiones de mensajes, agrupamiento, tráfico o diferencias de estrategia. La velocidad en SC del coche no es constante; el modelo tampoco reconstruye trenes de coches.

Con calendario histórico y paradas forzadas, en segundos:

| Escenario | Extra SC por vuelta | Total | Error absoluto medio/vuelta | Sesgo medio/vuelta | Déficit virtual (MJ) |
|---|---:|---:|---:|---:|---:|
| 2024 primeras 95 vueltas | 130 | 14749,802 | 24,991 | −2,454 | 49,771 |
| 2024 primeras 95 vueltas | 165,58 | 14901,463 | 18,013 | −0,857 | 69,894 |
| 2025 150 vueltas | 130 | 21989,450 | 12,045 | +2,148 | 119,696 |
| 2025 150 vueltas | 165,58 | 22314,071 | 17,376 | +4,312 | 154,981 |

La segunda hipótesis se obtuvo restando 126,239 s, mediana verde observada 2025, a 291,818 s. Mejora este tramo de 2024 pero empeora 2025; **se conserva el valor previo de 130 s**, pues una velocidad fija no explica ambas carreras. Los ensayos fuerzan información histórica y el déficit virtual indica una limitación adicional: el modelo no está reproduciendo los stints reales de energía, que no se conocen. Cambiar el extra SC puede desplazar los cruces, el solapamiento de eventos y la cuenta de déficits.

## Paradas

El [informe FIA de boxes 2024](https://fiawec.alkamelsystems.com/Results/13_2024/03_SPA%20FRANCORCHAMPS/536_FIA%20WEC/202405111300_Race/Hour%206/20_PitStops_Race_Hour%206.PDF#page=2) da para el #51 **74,412; 64,506; 73,192; 60,409; 63,696; 66,486 s** entre pit-in y pit-out. Los tres primeros pertenecen al tramo evaluado. Datos completos en `data/spa_2024_ferrari_51_pits.csv`; los de 2025 están en `data/spa_2025_ferrari_51_pits.csv`. La permanencia incluye trayecto y servicio y no determina el tiempo perdido frente al coche en pista. No hay velocidad de referencia ni división medida entre servicio, tránsito y tiempo equivalente de pista; por ello no se ha modificado arbitrariamente el modelo de paradas. Las pruebas de sensibilidad 2025 se mantienen en `VALIDACION_SPA_FUERA_DE_MUESTRA.md`.

## Reproducir y alcance

Con los dos ZIP Timing71 descritos en `VALIDACION_SPA_FUERA_DE_MUESTRA.md`:

```powershell
.\.venv\Scripts\python.exe scripts\diagnose_spa.py
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
```

Monte Carlo actualizado Spa, 100 escenarios semilla 42: percentiles de vueltas 10/50/90 **142/153,5/163**, paradas **5/6/6**. La comparación de 2024 utiliza solo 95 vueltas antes de la bandera roja y está condicionada a eventos y paradas de replay, no es una predicción completa. La siguiente validación necesita tiempos de servicio medidos, posición de pit-in/pit-out, agrupamiento y otras carreras fuera de muestra.
