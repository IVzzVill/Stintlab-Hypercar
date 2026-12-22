# Spa: paradas oficiales 2025 y contraste con 2024

## Paradas del Ferrari #51 en 2025

El [informe oficial FIA WEC Pit Stop Analysis](https://fiawec.alkamelsystems.com/Results/14_2025/03_SPA%20FRANCORCHAMPS/597_FIA%20WEC/202505101400_Race/06_Hour%206/20_PitStops_Race_Hour%206.PDF#page=3) registra horas locales y permanencia entre las líneas de cronometraje de pit. El PDF tiene dos columnas intercaladas: se han seleccionado únicamente las siete filas #51.

| Parada | Entrada local | Salida local | Pit-in a pit-out (s) | Marcador de replay, después de vuelta |
|---:|---|---|---:|---:|
| 1 | 14:54:44,840 | 14:55:52,669 | 67,829 | 24 |
| 2 | 15:25:10,681 | 15:26:07,652 | 56,971 | 35 |
| 3 | 16:32:04,555 | 16:33:12,614 | 68,059 | 63 |
| 4 | 17:17:37,166 | 17:18:44,065 | 66,899 | 80 |
| 5 | 17:50:41,535 | 17:51:31,647 | 50,112 | 93 |
| 6 | 19:00:04,957 | 19:01:25,662 | 80,705 | 122 |
| 7 | 19:48:40,484 | 19:49:18,061 | 37,577 | 144 |

Total: 428,152 s. El CSV `data/spa_2025_ferrari_51_pits.csv` conserva esos valores. Con el origen en el mensaje de verde de 14:00:52,320, cuatro entradas preceden al cruce usado como marcador en unos 5,35 s: la entrada física y la línea de meta no coinciden. El motor aplica la pérdida en un cruce de meta, no en la posición física de pit-in; por ello la asignación de segundos a cada vuelta es aproximada.

El tiempo entre líneas **no es la pérdida neta respecto a permanecer en pista**. Sustituir la parada simulada por ese tiempo completo contaría doble el tramo de pista. A falta de una trayectoria cronometrada equivalente, se ensayaron tránsitos desplazados de 20, 25 y 30 s, expresamente hipotéticos; pérdida añadida = tiempo oficial menos tránsito hipotético. Sin modificar ningún parámetro del motor, y forzando los marcadores y el calendario reconstruidos, se obtiene:

| Tránsito supuesto | Total simulado (s) | Error absoluto medio vuelta (s) | Sesgo (s/vuelta) |
|---:|---:|---:|---:|
| 20 | 21875,255 | 11,438 | +1,386 |
| 25 | 21852,722 | 11,532 | +1,236 |
| 30 | 21822,582 | 11,651 | +1,035 |

Referencia 2025: 21667,299 s. Los valores no identifican la pérdida neta ni justifican cambiar el parámetro de 28 s de pit lane o el modelo de servicio. Estos ensayos conocen las paradas y el calendario reales, por lo que no son predicciones.

## Contraste independiente: Ferrari #51 en Spa 2024

Se usa el perfil 2025 sin reajustar. La [clasificación FIA 2024](https://www.fia.com/events/world-endurance-championship/season-2024/totalenergies-6-hours-spa-francorchamps/race) indica 141 vueltas y seis paradas para el #51. La carrera tuvo una bandera roja larga y reanudación; el motor no representa la suspensión y reanudación, por lo que comparar directamente las 141 vueltas con una simulación convencional de seis horas sería engañoso.

El [replay de terceros](https://archive.timing71.org/replays/3abe280e-923d-4a4e-97e2-0307839c84b9) termina durante la interrupción. Para el ensayo se usan las **primeras 95 vueltas antes de la bandera roja**, con sus tres marcadores de parada y neutralizaciones del replay. La primera vuelta en el replay, 144,506 s, difiere del [análisis oficial](https://fiawec.alkamelsystems.com/Results/13_2024/03_SPA%20FRANCORCHAMPS/536_FIA%20WEC/202405111300_Race/Hour%206/23_Analysis_Race_Hour%206.PDF#page=18): se reemplazó por el valor FIA, 133,294 s. Tras esa corrección, la suma a vuelta 95 es 14982,890 s, igual al acumulado del informe oficial. Esto comprueba algunos hitos y el acumulado, no cada vuelta individual ni la precisión física de los mensajes.

Con esos eventos y paradas impuestos, tráfico y ruido con semillas fijas 42 y 43, y la misma política por defecto de 2025:

- Vuelta 95: observado 14982,890 s; simulado 14749,802 s, **233,088 s más rápido**.
- Error absoluto medio 24,991 s/vuelta; sesgo −2,454 s/vuelta. La alineación de eventos entre trayectorias y la asignación de paradas por cruce afectan al error por vuelta.
- En 71 vueltas observadas sin solapamiento con eventos del replay ni marcadores adyacentes, mediana observada 129,877 s. Entre las 64 de ellas que el simulador también describe completamente en verde, el sesgo medio es −3,682 s/vuelta. Es un filtro aproximado: no elimina todo el tráfico ni amarillas locales.

Este ensayo usa una carrera distinta, pero está **condicionado** a eventos, paradas y número de vueltas conocidos. Demuestra que el perfil 2025 no generaliza fielmente al ritmo de 2024; cambios de BoP, condiciones, pilotos y límites del modelo pueden contribuir. No se ha ajustado el modelo a estos datos de evaluación. Faltan la carrera completa en el replay, tiempos de servicio por operación, calibración de neutralizaciones y validación sobre más carreras.

## Reproducir

Descargar los ZIP de [Spa 2025](https://s3.us-east-005.backblazeb2.com/t71-archive/FIA%20WEC%20-%202025%20TotalEnergies%206%20Hours%20of%20Spa-Francorchamps%20-%20Race.zip) y [Spa 2024](https://archive.timing71.org/download/3abe280e-923d-4a4e-97e2-0307839c84b9) como `data/timing71_spa_2025.zip` y `data/timing71_spa_2024.zip`. Desde la raíz:

```powershell
.\.venv\Scripts\python.exe scripts\compare_spa_validation.py
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
```

El script valida la coherencia de las siete duraciones y los hitos de replay, y regenera `data/spa_2024_ferrari_51_replay_prefix.csv`. Los archivos ZIP no se incluyen en el repositorio.
