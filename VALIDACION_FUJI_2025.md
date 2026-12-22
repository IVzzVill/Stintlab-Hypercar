# Fuji 2025 · calibración orientativa del Ferrari #83

## Referencias verificables

La [clasificación FIA](https://www.fia.com/events/world-endurance-championship/season-2025/6-hours-fuji/race-classification) registra para el #83 **202 vueltas, 6 paradas, 6:01:37,156 y vuelta rápida 1:31,566**. El [análisis oficial por sectores](https://fiawec.alkamelsystems.com/Results/14_2025/07_FUJI%20SPEEDWAY/626_FIA%20WEC/202509281100_Race/06_Hour%206/23_Analysis_Race_Hour%206.PDF) permite contrastar tiempos y sectores; [FIA WEC publica la longitud de 4,563 km](https://www.fiawec.com/en/race/6-hours-of-fuji-2025) y el [BoP FIA asigna 893 MJ al 499P](https://www.fia.com/sites/default/files/wec_2025_d41_hypercar_bop_19092025.pdf). El inicio programado es a las 11:00 hora local.

El [replay Timing71](https://archive.timing71.org/replays/9bd1ac97-7b84-4d53-9872-9d47b6080fd6) es una grabación de terceros, no un archivo FIA independiente. De él se extrajeron 202 vueltas consecutivas y sus tres sectores: suman **21697,156 s**, cada suma de sectores coincide con su vuelta y la más rápida coincide con la clasificación. El primer tiempo también coincide con el análisis por sectores. Estas comprobaciones no verifican independientemente todos los registros. Archivos: `data/fuji_2025_ferrari_83_laps.csv` y `data/fuji_2025_neutralizations_replay.csv`.

## Paradas oficiales

El [informe FIA de boxes](https://fiawec.alkamelsystems.com/Results/14_2025/07_FUJI%20SPEEDWAY/626_FIA%20WEC/202509281100_Race/06_Hour%206/20_PitStops_Race_Hour%206.PDF#page=3) registra las siguientes entradas y salidas en hora local; el marcador de vuelta viene del replay:

| Parada | Marcador tras vuelta | Entrada | Salida | Tiempo pit-in/pit-out (s) |
|---:|---:|---|---|---:|
| 1 | 25 | 11:44:46,267 | 11:46:17,530 | 91,263 |
| 2 | 69 | 13:00:24,884 | 13:01:50,920 | 86,036 |
| 3 | 71 | 13:08:00,411 | 13:08:40,508 | 40,097 |
| 4 | 78 | 13:30:01,684 | 13:30:50,170 | 48,486 |
| 5 | 120 | 14:47:37,193 | 14:49:04,453 | 87,260 |
| 6 | 164 | 16:01:23,861 | 16:02:50,802 | 86,941 |

Datos en `data/fuji_2025_ferrari_83_pits.csv`. Los 440,083 s sumados incluyen tránsito y servicio: **no son pérdida neta de carrera** ni cantidades de energía cargadas. El modelo aplica paradas en cruces de meta y sus pérdidas de boxes siguen siendo supuestos.

## Neutralizaciones reconstruidas

Segundos desde el mensaje `GREEN FLAG` del replay; los tiempos son de recepción reconstruidos, no un registro FIA certificado:

| Estado | Inicio (s) | Final (s) |
|---|---:|---:|
| FCY | 963,7 | 1279,2 |
| VSC | 2583,7 | 3042,0 |
| SC | 3042,0 | 3678,0 |
| VSC | 7278,7 | 7737,1 |
| SC | 7737,1 | 9421,5 |
| FCY | 12723,7 | 12952,2 |
| SC | 12952,2 | 14132,8 |
| FCY | 14853,7 | 15153,9 |
| FCY | 16323,7 | 16443,9 |
| FCY | 18363,7 | 18454,3 |

Se observan **3 SC, 2 VSC y 5 FCY**. El generador usa tasas descriptivas de esta sola carrera: 3/6 SC/h, duración media 1167 s; 5/6 FCY/h, duración 211 s; VSC previa a SC con probabilidad 2/3 y duración 458 s. Dos VSC preceden a SC y una FCY también precede a SC; el generador modela la primera relación, pero no reproduce la dependencia FCY→SC ni el agrupamiento. No son probabilidades generales de Fuji. Se mantiene el extra SC de 100 s/vuelta como supuesto.

## Cambios de perfil

- Hora de salida 11:00 local y duración 6 h. El dashboard utiliza ahora esa hora en la curva térmica.
- En 162 vueltas filtradas sin solapamiento con la cronología ni marcadores de parada adyacentes, la mediana fue **93,218 s**. El ritmo base pasa de 92 a **91,5 s**; el modelo añade tráfico, temperatura y degradación. El filtro no elimina todas las amarillas locales o el tráfico.
- Reparto temporal de sectores **24,14 % / 31,46 % / 44,40 %**, estimado a partir de medianas de tiempos de esas vueltas. Los límites físicos de 1500 y 3000 m siguen siendo estimaciones, no posiciones FIA verificadas.
- Consumo verde **20 MJ/vuelta** en lugar de 30,5. Es una hipótesis coherente con los tramos entre paradas de hasta unas 44 vueltas y el límite de 893 MJ, no una medición: las paradas incluyen neutralizaciones y no conocemos energía restante ni recargas. El modelo simplifica los límites pit-out/pit-in. La pérdida de pit lane de 25 s sigue siendo una hipótesis.

## Resultados y límites

En 100 escenarios, semilla 42 y estrategia por defecto, antes de los cambios los percentiles 10/50/90 eran **214,9 / 223 / 224 vueltas** y **7 / 7 / 7 paradas**; después son **188,9 / 204 / 215,1 vueltas** y **3 / 4 / 4 paradas**. La referencia del #83 fue 202 vueltas y 6 paradas. El ritmo agregado se acerca, pero el modelo reproduce peor el número de paradas: no representa necesariamente las decisiones, incidencias o restricciones reales del equipo. No debe optimizarse para igualar solo una cifra.

En una comparación **condicionada a las 202 vueltas, seis marcadores de parada y neutralizaciones del replay**, con semillas 42 y 43 y pérdidas de pit simuladas:

| Hipótesis de consumo | Tiempo simulado (s) | Error absoluto medio (s/vuelta) | Sesgo (s/vuelta) | Déficit virtual acumulado |
|---|---:|---:|---:|---:|
| 30,5 MJ/vuelta | 24780,512 | 29,455 | +15,264 | 1328,302 MJ |
| 20 MJ/vuelta | 22057,034 | 8,670 | +1,782 | 0 MJ |

Referencia: 21697,156 s. Con 20 MJ/vuelta la diferencia total es **+359,878 s**. El consumo de 30,5 produce déficits y penalizaciones simuladas que distorsionan la comparación. El ensayo utiliza información futura y la misma carrera empleada para ajustar parámetros: **no es una validación independiente ni prueba el consumo real**. Las diferencias por vuelta también dependen de asignar las paradas a cruces y del modelo simplificado de SC y tráfico. Para mejorar se necesitan tiempos de referencia pit-in/out en pista, información de energía y carreras independientes.

## Reproducir

Descarga el [ZIP del replay](https://s3.us-east-005.backblazeb2.com/t71-archive/2025-09-28%2001-57%20FIA%20WEC%20-%206%20Hours%20of%20Fuji%20-%20Race.zip) como `data/timing71_fuji_2025.zip`. Desde la raíz del proyecto:

```powershell
.\.venv\Scripts\python.exe scripts\validate_fuji_2025.py
.\.venv\Scripts\python.exe -m pytest -p no:cacheprovider
```

El script comprueba cantidad, suma y mejor vuelta, reconstruye intervalos, ejecuta el contraste y regenera los CSV de vueltas y eventos. El ZIP no se incluye en el repositorio.
