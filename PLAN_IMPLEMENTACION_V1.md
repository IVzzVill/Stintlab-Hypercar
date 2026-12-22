# Plan de implementación: entregables 1 y 2

Alcance aprobado: estructura y motor Python, más pruebas unitarias. No implementar API ni dashboard en esta etapa. La especificación y sus advertencias permanecen vigentes.

1. Definir modelos validados y parámetros reproducibles, con unidades explícitas.
2. Implementar funciones puras de temperatura, degradación y balance energético.
3. Generar calendarios compartidos con SeedSequence y resolver estados solapados por prioridad.
4. Implementar simulación de estrategias, paradas, cruce posterior al tiempo de carrera y bandera común A/B.
5. Calcular clasificación, empates y métricas sin mezclar tiempos de distintas distancias.
6. Crear pruebas de física, energía, eventos, reproducibilidad y final de carrera. Ejecutar pytest e informar el resultado antes de iniciar los siguientes entregables.

Los valores iniciales son hipótesis configurables; la simulación no representa cumplimiento reglamentario completo. El objetivo de rendimiento se comprobará por separado y no se supone alcanzado.
