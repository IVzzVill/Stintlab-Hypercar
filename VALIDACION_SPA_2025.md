# Calibración orientativa: Spa-Francorchamps 2025

## Fuentes y verificación

La [clasificación FIA](https://www.fia.com/events/world-endurance-championship/season-2025/totalenergies-6-hours-spa-francorchamps/race) identifica al Ferrari 499P #51 como ganador con 150 vueltas, 7 paradas y 6:01:07,299; vuelta rápida 2:03,799. El #83 no es el ganador de Spa: no se comparan sus 111 vueltas con las del #51. La longitud de [7,004 km es FIA WEC](https://www.fiawec.com/en/race/totalenergies-6-hours-of-spa-francorchamps-2025) y el [BoP FIA asigna 897 MJ](https://www.fia.com/sites/default/files/wec_2025_d24_hypercar_bop_05052025.pdf) al 499P.

El [replay de Timing71](https://s3.us-east-005.backblazeb2.com/t71-archive/FIA%20WEC%20-%202025%20TotalEnergies%206%20Hours%20of%20Spa-Francorchamps%20-%20Race.zip) es una grabación de terceros, no el registro oficial original. Se extrajeron los tiempos de vuelta visibles del #51: el CSV contiene las 150 vueltas consecutivas, suma 21.667,299 s y su mínimo es 123,799 s, en acuerdo con la clasificación. Esas comprobaciones no verifican cada registro de manera independiente. Los mensajes y tiempos de eventos son los mostrados en el replay y no se presentan como una cronología FIA certificada.

## Cronología reconstruida

Segundos desde el mensaje GREEN FLAG inicial del replay; VSC se distingue de FCY en el motor; ambos utilizan la misma aproximación de velocidad.

| Tipo | Inicio (s) | Final (s) |
|---|---:|---:|
| FCY | 2872,8 | 2978,3 |
| VSC | 4447,8 | 5150,1 |
| SC | 5150,1 | 6131,1 |
| SC | 10771,6 | 12191,0 |
| VSC | 13687,8 | 14365,4 |
| SC | 14365,4 | 14895,9 |
| FCY | 19282,8 | 19357,9 |
| FCY | 20317,8 | 20377,8 |

El contador de paradas del replay cambia tras las vueltas 24, 35, 63, 80, 93, 122 y 144. Los tiempos oficiales de entrada y salida se incorporaron después; véase el contraste y las limitaciones de pérdida neta en [VALIDACION_SPA_FUERA_DE_MUESTRA.md](VALIDACION_SPA_FUERA_DE_MUESTRA.md).

## Ajustes y resultados

- Ritmo base de 126 a 124,5 s, al que el motor añade tráfico y degradación. Mediana observada en 118 vueltas filtradas sin paradas ni solapamiento con los intervalos anteriores: 126,239 s. La exclusión de tráfico y amarillas locales no es completa.
- SC: 3/6 por hora, duración media 977 s. FCY: 3/6 por hora y duración media 80,2 s. VSC: en 2 de 3 despliegues de SC observados, duración media aproximada 690 s, precediendo al SC. No se generan Slow Zones genéricas para Spa por defecto. Estas tasas son descriptivas de una sola carrera, no probabilidades universales. El generador sigue siendo una aproximación Poisson y permite solapamientos.
- Se conservan 36 MJ/vuelta, pit lane de 28 s y los parámetros de SC/FCY por vuelta como supuestos: no son medidas verificadas. La geometría y el reparto temporal de sectores son estimados.
- 100 carreras, semilla 42, estrategia por defecto: antes del ajuste percentiles 10/50/90 de vueltas **155/163/165**; con VSC asociado al SC **142/153,5/163**. Las paradas simuladas dan **5/6/6**, frente a 7 reales. El resultado depende de la semilla, la política y la distribución simplificada de eventos.
- Ensayo condicionado al calendario reconstruido, 150 vueltas y siete marcadores de parada: **21.989,450 s** simulados frente a **21.667,299 s** reales; error absoluto medio por vuelta **12,045 s** y sesgo medio **+2,148 s/vuelta**. Fuerza información futura, no es predicción independiente; las duraciones de parada son simuladas. Los errores pueden desplazarse entre vueltas por cómo se representan las paradas.

Ajustar y evaluar en la misma carrera no constituye validación externa. Para avanzar hacen falta parciales y pit-in/pit-out oficiales, velocidad bajo SC/VSC y otras carreras, además de datos de energía y telemetría. El comportamiento de lift and coast sigue sin validar.

## Reproducir

Descarga el replay enlazado en `data/timing71_spa_2025.zip` y ejecuta desde la raíz:

```powershell
.\.venv\Scripts\python.exe scripts\validate_spa_2025.py
```

El script comprueba continuidad, suma, vuelta rápida y número de paradas antes de sobrescribir `data/spa_2025_ferrari_51_laps.csv`, y muestra los intervalos y comparaciones. La semilla es 42; el replay condicionado usa semillas 42 y 43. No hace descargas por sí mismo.
