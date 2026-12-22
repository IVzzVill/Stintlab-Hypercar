# Calibración exploratoria: Le Mans 2025

StintLab Hypercar is an independent, non-commercial portfolio project. It is not affiliated with or endorsed by the FIA, WEC, any manufacturer, or any circuit.

## Referencia observada

- Clasificación FIA: Ferrari 499P #83, 387 vueltas, 24:02:53.332 y 32 paradas. Mejor vuelta 3:26.562, que no equivale al ritmo medio en verde. https://api.fia.com/events/world-endurance-championship/season-2025/24-hours-le-mans/race-classification
- El ACO informa 45:10.234 de tiempo acumulado en boxes para el #83, alrededor de 84,7 s por parada. Es tiempo de pit-in a pit-out, no una medición directa de la pérdida neta frente al paso por pista. https://www.24h-lemans.com/en/news/pit-stop-tactics-a-major-factor-at-the-24-hours-of-le-mans-60740
- La BoP oficial asigna al Ferrari 499P 896 MJ por stint y 1,2 s adicionales de conexión para Le Mans. https://api.fia.com/sites/default/files/wec_2025_d29_hypercar_bop_03062025.pdf
- La FIA define una tasa de reposición virtual igual a energía por stint/40 s. https://www.fia.com/sites/default/files/wec_2025_d06_hypercar_technical_information_12022025.pdf
- El ACO informa una única intervención de Safety Car; un solo evento no estima de forma fiable su frecuencia. https://www.24h-lemans.com/en/news/more-key-facts-and-figures-from-the-93rd-24-hours-of-le-mans-59817

## Cambios y método

El perfil predeterminado representa de forma aproximada un Ferrari 499P en Le Mans 2025. Se cambia energía de 900 a 896 MJ y tiempo adicional de conexión de 2 a 1,2 s, según BoP. Se conserva la recarga de depósito lleno en 40 s. La pérdida neta de carril pasa de 25 a 35 s y el servicio de neumáticos de 20 a 18 s: ambos son supuestos del modelo, no mediciones directas. No se suma el tiempo completo de pit-in a pit-out a una vuelta normal, porque duplicaría el tiempo de pista que sustituye. El tiempo medio observado de 84,7 s sirve solo para verificar el orden de magnitud.

El tiempo base de vuelta pasa de 208 a 213 s. Es un parámetro efectivo ajustado al resultado agregado, no una medición independiente de ritmo verde: absorbe efectos no modelados como tráfico, variabilidad de ritmo, neutralizaciones y diferencias de pit. Se ajustó exploratoriamente con 30 simulaciones, semilla 42, doble stint, sin lift, probando 208, 211, 213 y 215 s; las medianas de vueltas fueron 396, 390, 387 y 384, respectivamente. El valor de 213 s también produjo una mediana de 32 paradas. Esto es ajuste sobre el mismo resultado que se usa como referencia, no validación independiente.

Los coeficientes de neumáticos, tráfico, clima, duraciones/frecuencias de neutralización y ahorro energético continúan siendo supuestos. La carrera real incluyó una distribución de vueltas y tiempos de parada que no se ha incorporado. El modelo no representa agrupamiento completo de Safety Car, rivales, lluvia ni averías. Los resultados de otras estrategias, el 100 % de victorias de una comparación y la incertidumbre no están validados con datos reales. Para una validación independiente se requieren series de vueltas y paradas y otra carrera o subconjunto reservado.

## Reproducibilidad

Desde la raíz del proyecto: `python scripts/calibrate_le_mans_2025.py`. El script usa la semilla y parámetros indicados y presenta medianas de vueltas y paradas. La prueba automatizada admite una banda amplia; no demuestra capacidad predictiva.
