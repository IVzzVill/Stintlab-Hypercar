# Visión de producto: StintLab

StintLab pretende ayudar a comparar decisiones de estrategia de resistencia en distintos circuitos y condiciones: energía, neumáticos, paradas, tráfico, clima y neutralizaciones. El valor es mostrar compensaciones y riesgos con hipótesis transparentes y escenarios reproducibles; Le Mans 2025 es un caso de contraste, no el único destino del producto.

## Estado actual

Simulador Monte Carlo, comparación A/B, API con historial, dashboard, parámetros de escenario y referencia histórica de Le Mans 2025. La opción personalizada cambia parámetros de ritmo, temperatura, consumo y boxes, pero aún usa geometría y supuestos de Le Mans. El modelo no predice resultados reales con precisión demostrada.

## Desarrollo prioritario

1. **Datos de circuito versionados:** nombre, longitud, sectores, límites de velocidad, pit lane, hora de salida y perfiles BoP/coche por temporada y evento, con procedencia de cada cifra. Integrar el motor de posición con esos perfiles, sin usar puntos de Le Mans para otros circuitos.
2. **Condiciones y escenarios:** meteorología por tiempo (temperatura, lluvia y transición de agarre), tráfico por categorías y calendario o probabilidad de neutralizaciones específicos de cada prueba. Primero exponer supuestos editables; calibrar con datos verificables.
3. **Paradas y energía:** separar pit-in/pit-out, tiempo en pista sustituido, servicio, manguera y tareas simultáneas; usar datos observados cuando se disponga y mantener estimaciones identificadas. Reproducir política de carga parcial sin asumir que todo cruce por boxes reposta.
4. **Estrategias accionables:** paradas por ventana, ahorro variable, cambios de neumáticos y respuesta a eventos. Comparar distribuciones emparejadas, no solo carreras individuales; añadir optimización una vez que el simulador esté validado.
5. **Validación independiente:** datos de al menos otra carrera o edición reservados para prueba; comparar ritmo en verde, stints, pits, energía cuando haya telemetría y distancia final. Publicar incertidumbre y errores, no presentar un ajuste histórico como predicción.
6. **Producto y portafolio:** perfiles seleccionables, comparaciones explicables, exportación de resultados, historial, documentación profesional, licencia abierta, empaquetado y pruebas de interfaz y API. Medir el rendimiento para 1000 simulaciones con un equipo de referencia antes de prometer una cifra.

Evitar atribuir un perfil genérico a Spa, Sebring u otra pista hasta contar con datos de geometría, reglamento y calibración pertinentes.
