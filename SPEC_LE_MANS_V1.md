# Especificación técnica: Le Mans Hypercar Strategy & Energy Optimizer v1

Estado: propuesta para implementación · 21 de diciembre de 2026

## 1. Objetivo y límites

Simulador de ingeniería de estrategia Hypercar (proyecto de portafolio profesional, configurable y auditable), con Monte Carlo reproducible, comparación de dos políticas, API e interfaz. Primer perfil: Le Mans genérico; duraciones de 6, 12 y 24 horas son escenarios sobre este mismo circuito, no modelos validados de Spa o Sebring. No es una herramienta oficial ni reproduce íntegramente los reglamentos o el comportamiento de un automóvil real. El término «ganar» significa terminar delante del otro coche simulado, no vencer a toda la parrilla.

Fuera de v1: parrilla completa, dinámica longitudinal, predicción meteorológica real, lluvia, averías, pilotos, reglas completas de clasificación, Safety Car con agrupamiento real, y optimización global. No se prometen paradas óptimas sin implementar un optimizador.

## 2. Investigación y decisiones de diseño

- Las 24 Horas de Le Mans 2025 terminaron con 387 vueltas para el ganador. El número de vueltas debe ser resultado de una carrera por tiempo, no una entrada fija. [Clasificación FIA WEC](https://www.fiawec.com/en/race/summary/4933).
- La FIA define energía virtual por stint, medida a partir de sensores de par, con límite BoP y recarga virtual a una tasa determinada; el déficit debe compensarse y puede ocasionar una penalización. Se distinguen primer stint, último stint y tiempo adicional de conexión. [Información técnica Hypercar 2026](https://www.fia.com/sites/default/files/wec_2026_d01_hypercar_technical_information_amended_25032026.pdf). El perfil v1 es una aproximación configurable y no afirma cumplimiento reglamentario.
- En 2025 el Ferrari ganador promedió aproximadamente 12 vueltas por stint y logró 15 durante una neutralización. Es una referencia cualitativa, no una prueba de calibración. [ACO: estrategia Ferrari](https://www.24h-lemans.com/en/news/2025-24-hours-of-le-mans-focus-on-af-corse-s-ferrari-499p-tyre-strategy-59862).
- Le Mans distingue Slow Zone, FCY y Safety Car; el procedimiento histórico incluye agrupamiento, restricciones de pits y esperas. El detalle depende del evento y edición. V1 usa un modelo agregado explícitamente simplificado, sin prometer reproducirlo. [ACO: procedimiento de 2024](https://www.24h-lemans.com/en/news/all-you-need-to-know-about-the-safety-car-procedure-at-the-24-hours-of-le-mans-58788); [reglamento deportivo FIA 2026](https://api.fia.com/system/files/documents/2026_fia_world_endurance_championship_sporting_regulations_clean_v1.2wmsc.pdf).
- Las clarificaciones FIA de agosto 2026 describen cierres de pit y excepciones para un procedimiento concreto. No deben extrapolarse automáticamente a todas las fases o ediciones de Le Mans. [FIA, aclaraciones deportivas 2026](https://api.fia.com/sites/default/files/wec_2026_d18_all_sporting_clarifications_26082026.pdf).

## 3. Contrato de carrera

Tiempo en segundos, energía en MJ, distancia en km y temperatura en °C. Inicio en t=0; reloj local configurable para temperatura. Bandera a duración D cuando el líder virtual cruza meta por primera vez en o después de D. En v1 de un solo coche cada trayectoria usa su propio cruce posterior a D; en comparación A/B, la bandera común ocurre en el primer cruce posterior a D entre ambos coches, y cada coche termina en su primer cruce a partir de esa bandera. Clasificar por vueltas completas y, a igualdad, por instante de cruce. Empate exacto se registra por separado. No se modelan descalificaciones reglamentarias ni condiciones oficiales de clasificación.

Una carrera termina siempre que el horizonte de seguridad sea excedido: devolver error explícito, nunca resultados parciales silenciosos. Cada vuelta registra el instante de cruce, incluyendo el tiempo adicional de pit. Si una parada coincide con la última vuelta, su duración forma parte del cruce; la política no debe programar una parada tras la finalización.

## 4. Entradas y parámetros

Esquemas Pydantic con validación estricta y unidades en nombres. Configuración serializable, versión de modelo y perfil; rechazar valores no finitos y campos desconocidos.

| Campo | Valor inicial ilustrativo | Restricción |
|---|---:|---|
| duration_hours | 24 | 6, 12 o 24 |
| n_simulations | 1000 | 100–2000 API; motor admite 1 para pruebas |
| seed | 42 | entero no negativo |
| base_lap_s | 208 | > 0 |
| track_length_km | 13.626 | > 0 |
| stint_energy_limit_mj | 900 | > 0; no se atribuye a un coche específico |
| energy_per_green_lap_mj | 72 | > 0; ~12 vueltas antes del margen |
| lift_fraction | 0 | 0–0.10 |
| lift_penalty_s_at_10pct | 1.8 | >= 0 |
| tyre_compound | medium | soft / medium / hard |
| tyre_max_stints | 2 | 1–3 |
| reserve_mj | 15 | >= 0 y menor que límite |
| pit_lane_loss_s | 25 | >= 0; incluye entrada/salida, excluye servicio |
| full_refuel_time_s | 40 | > 0 |
| docking_time_s | 2 | >= 0; no añade energía |
| tyre_service_s | 20 | >= 0; adicional secuencial simplificado |
| pit_sigma_s | 1.5 | >= 0 |
| track_mean_c / amplitude_c | 26 / 12 | amplitud >= 0 |
| temperature_peak_local_hour | 15 | [0,24) |
| sc_rate_per_hour | 0.04 | >= 0, ilustrativo |
| slow_zone_rate_per_hour | 0.5 | >= 0, ilustrativo |

Valores de temperatura, degradación, tráfico, neutralización y boxes son supuestos de ingeniería pendientes de calibración. No equiparar temperatura ambiente a pista: el control de interfaz modifica un desplazamiento configurable de la curva de pista y lo explica.

## 5. Física y políticas

Temperatura al inicio de vuelta: T(t)=mean + amplitude*cos(2π*(local_hour(t)-peak_hour)/24). El inicio local y zona horaria se especifican en el perfil; v1 supone día de 24 horas sin cambio horario. Efecto de agarre: penalty_temp_s = k_temp * max(0, abs(T - optimum_c) - window_c)^2, con coeficientes por compuesto. No afirmar que T de pista determina físicamente la potencia: un término de ritmo por temperatura ambiente, si se habilita, es empírico y separado.

Edad del neumático expresada en vueltas completadas, sin reinicio al repostar. Degradación = a_compound*age + b_compound*age², más efecto térmico. Tabla inicial ilustrativa (a,b,optimum,window): soft (0.025,0.0008,30,8); medium (0.015,0.00045,28,10); hard (0.010,0.00025,26,12), segundos por las potencias correspondientes de edad. Limitar penalizaciones a valores configurables y documentar que no son datos medidos.

En verde, demanda energética por vuelta E=energy_per_green_lap_mj*(1-lift_fraction); penalización de ritmo = lift_penalty_s_at_10pct*lift_fraction/0.10. Neutralizaciones reducen el consumo mediante factores configurables. Comprobar la energía prevista antes de la vuelta, incluido margen; si se necesitaría exceder, parar al final de la vuelta anterior cuando sea posible. Si un evento imprevisto causa déficit, registrar magnitud y penalización configurable; no ocultarlo con un clamp. Una configuración incapaz de completar una vuelta desde depósito lleno se rechaza. La penalización v1 es un parámetro de escenario, no una tabla FIA verificada.

En pit: tiempo = pérdida de carril + docking + tiempo de carga + cambio de neumáticos si procede + ruido truncado para garantizar duración no negativa. Energía añadida = min(capacidad - energía actual, tasa_MJ_s * tiempo_carga), incluyendo recuperación de déficit antes de energía utilizable. Por defecto tasa = límite/40 s; docking no repone. Servicio de neumáticos secuencial es simplificación configurable. La política estándar reposta hasta capacidad cuando la próxima vuelta infringiría la reserva; cambia neumáticos al alcanzar tyre_max_stints. Opción oportunista: parada bajo SC si boxes están abiertos y energía restante está bajo un umbral explícito. Si falta energía antes de una ventana permitida, registrar una parada de emergencia simplificada y marcar el escenario; no inventar un procedimiento FIA exacto.

## 6. Eventos y comparación

Generar un calendario común en tiempo absoluto para cada escenario con procesos de Poisson por hora y duraciones positivas configurables; semilla y versión determinan el calendario. SC y Slow Zone son estados persistentes, no sorteos independientes en cada vuelta. V1 aplica a cada vuelta el estado presente en su inicio; solapamientos se resuelven SC > Slow Zone > verde. Duración y pérdidas son aproximaciones configurables. SC aumenta el tiempo de vuelta y reduce consumo; la pérdida de pit bajo SC se calcula explícitamente con un factor configurable, nunca se considera gratis. La agrupación y el cierre de boxes se representan mediante parámetros simplificados, sin modelar pelotones. Tráfico es una pérdida no negativa por vuelta con mayor intensidad nocturna, basada en hora local; no se simula cada adelantamiento.

A/B comparte calendario ambiental por escenario y fuentes de ruido identificadas; cada coche consulta el calendario en su propio tiempo. Usar subgeneradores independientes derivados de SeedSequence para entorno, tráfico y pits; vincular ruido de tráfico a intervalos temporales y número de escenario, no al orden de llamadas. El ruido propio de ejecución de pit puede ser independiente por coche. Registrar semilla y versión RNG. Un modo determinista con todo ruido desactivado facilita pruebas.

## 7. Resultados y métricas

Por coche: distribución de vueltas y tiempo de cruce, media y percentiles p10/p50/p90 de tiempo condicionados al mismo número de vueltas o desglosados por vueltas; no comparar directamente tiempos de finalización de carreras con distinto número de vueltas. Energía ahorrada es referencia contrafactual de consumo por vuelta sin lift en las vueltas efectivamente recorridas; no representa diferencia total entre estrategias con distinta distancia. Registrar paradas, vueltas de parada, cambios, energía, déficit y penalizaciones.

Comparación: victorias A, B y empates por clasificación; probabilidad A = victorias A/N, empates explícitos. Intervalo binomial Wilson 95 % para proporción de victorias A. Distribución de diferencia temporal solo para pares con igual número de vueltas, acompañada del tamaño de muestra; diferencia de vueltas para todos. Riesgo: frecuencia de déficit, paradas de emergencia y percentiles de paradas. Histograma por vueltas o tiempo condicionado. Trayectoria ilustrativa: escenario cuya vuelta y tiempo están más cerca de la mediana, con método documentado; no mezclar promedios de diferentes trayectorias como si fueran una real.

## 8. Arquitectura y API

Estructura: src/engine/{models,physics,simulator,events,metrics}.py; src/api/{database,db_models,main}.py; src/dashboard/app.py; tests/; pyproject.toml o requirements.txt; Dockerfile; README. Motor independiente de HTTP y base de datos. Pydantic valida entrada; arrays NumPy vectorizan escenarios, iteración secuencial por vueltas/eventos según necesidad. El calendario compartido se consulta por tiempo absoluto. Evitar almacenar trazas completas de 2.000 carreras: conservar resúmenes y una trayectoria seleccionada; las comparaciones necesitan cruces suficientes para resolver la bandera común.

POST /api/v1/simulate: configuración + semilla; devuelve run_id, versión, resumen, distribución, trayectoria y advertencias. POST /api/v1/compare: escenario común + estrategias A y B; devuelve métricas emparejadas, conteos, intervalo y resultados individuales. GET /api/v1/history?limit=50&offset=0: resúmenes paginados, máximo 100. GET /health: estado de proceso; no implica que la base de datos esté disponible. Validación inválida: HTTP 422 con detalles; fallo de persistencia: 503, sin afirmar que se guardó. Ejecución síncrona v1; límite de solicitudes y timeout documentados. OpenAPI es contrato canónico.

SQLite con SQLAlchemy: tabla runs (id UUID, created_at UTC, kind, model_version, seed, request_json, summary_json); transacción por ejecución, índices por fecha, sin guardar arrays enormes. URL por DATABASE_URL, SQLite local por defecto. Persistencia PostgreSQL requiere driver e integración probada; no declarar compatibilidad probada sin ejecutarla. El modo local del dashboard llama el mismo motor y muestra «sin guardar»; solo hace fallback para fallos de conexión, no para errores de validación o respuesta del servidor.

## 9. Dashboard

Barra lateral: duración, N, semilla, estrategia de neumáticos, lift, frecuencia SC y desplazamiento térmico; dos configuraciones A/B editables. Mostrar unidades, supuestos y advertencia de modelo simplificado. Gráficas Plotly: distribución de resultados condicionada a vueltas; temperatura y banda de agarre del compuesto; ritmo, edad de neumáticos y paradas en trayectoria representativa; energía virtual vs límite y cero. Mostrar tasa de infracciones y métodos de comparación; informar cuando una distribución condicionada no tiene muestras. Accesibilidad: etiquetas, contraste y alternativas tabulares; tema oscuro configurable.

## 10. Validación y aceptación

- Pruebas deterministas: curva térmica en máximo/mínimo, degradación monótona, conservación y reposición de energía, déficit registrado, duración de parada, cambio de neumáticos y límite de configuraciones imposibles.
- Final de carrera: cruce exactamente en D, primer cruce posterior, bandera común A/B con coches en distintas vueltas y mismo número de vueltas con distinto tiempo. Política no realiza paradas tras la bandera final.
- Eventos: calendario reproducible, duración y prioridad de solapamientos, consulta por reloj propio, ventana de pit y contingencia de emergencia. Dos estrategias idénticas sin ruido propio deben empatar exactamente.
- API: 422 para entrada inválida, persistencia transaccional, paginación, fallo de DB, contrato JSON y fallback local solo por conexión. Semilla y perfil sobreviven al historial.
- Pruebas de sensibilidad: consumo y degradación mayores no deben mejorar un escenario determinista idéntico cuando se fija la política; evitar afirmar monotonía global cuando cambian ventanas de pit o eventos.
- Calibración: contrastar la distribución de vueltas, longitudes de stint y paradas con datos públicos 2025; registrar fuentes, condiciones y discrepancias. No ajustar y evaluar contra la misma carrera sin advertirlo. Resultados de 2025 no prueban capacidad predictiva.
- Rendimiento: objetivo aspiracional <2 s para 1000 × 24 h; benchmark separado de pytest funcional, especificar CPU, SO, Python, NumPy, semilla, calentamiento, mediana de al menos cinco ejecuciones y si incluye serialización. No bloquear CI genérica por rendimiento dependiente del equipo.

## 11. Entregables y secuencia

1. Esquemas, perfiles, reglas de final y pruebas deterministas.
2. Motor de energía, neumáticos, pits y eventos; comparación emparejada.
3. Pruebas estadísticas, casos históricos y benchmark reproducible.
4. API, persistencia e integración.
5. Dashboard, Docker, README de instalación, parámetros y limitaciones.

Criterio de salida: pruebas funcionales pasan; comparación reproducible, historial y modo local funcionan; fuentes e hipótesis visibles; benchmark medido y documentado aunque no alcance la meta. Licencia open source concreta queda por seleccionar antes de publicar.

