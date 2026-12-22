"""Pit-wall dashboard for paired strategy exploration."""
import os
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from src.dashboard.service import (run_comparison, results_summary, common_laps, comparison_diagnostics,
    sensitivity_grid, build_report, report_json, report_csv, display_kpis, FUJI_NOTE, comparison_matrix)
from src.dashboard.style import CSS, BLUE, WHITE, MUTED, GRID, AMBER, apply_plot_theme
from src.engine.physics import track_temperature, TYRES
from src.engine.models import RaceConfig, Strategy
from src.engine.optimizer import optimize
from src.engine.circuits import get_circuit

st.set_page_config(page_title='StintLab Hypercar', layout='wide')
st.markdown(CSS, unsafe_allow_html=True)
st.markdown('<p class="pitwall-eyebrow">STINTLAB / RACE ENGINEERING</p><p class="pitwall-title">Strategy Control</p><p class="pitwall-subtitle">SIMULATION CONSOLE &nbsp; / &nbsp; HYPERCAR ENDURANCE</p>', unsafe_allow_html=True)

with st.sidebar:
    circuit_section = st.container()
    strategy_section = st.container()
    weather_section = st.container()
    with circuit_section:
        st.subheader('Circuito y Monte Carlo')
        profile = st.selectbox('Perfil del circuito', ['Le Mans 2025 · referencia', 'Spa 2025 · referencia', 'Fuji 2025 · estimación', 'Escenario personalizado'])
        custom = profile == 'Escenario personalizado'
        custom_base = st.selectbox('Geometría de referencia', ['Le Mans', 'Spa', 'Fuji 2025 · estimación']) if custom else None
        is_fuji = profile == 'Fuji 2025 · estimación' or custom_base == 'Fuji 2025 · estimación'
        circuit_id = 'fuji_2025' if is_fuji else 'spa_2025' if profile == 'Spa 2025 · referencia' or custom_base == 'Spa' else 'lemans_2025'
        circuit = get_circuit(circuit_id)
        base_lap, energy_limit, energy_lap, pit_loss, amplitude = circuit.base_lap_s, circuit.energy_limit_mj, circuit.energy_per_lap_mj, circuit.pit_lane_loss_s, 12.0
        if is_fuji:
            st.warning(FUJI_NOTE)
        elif circuit_id == 'spa_2025':
            st.caption('Spa: longitud y BoP publicadas; sectores, ritmo y boxes son aproximaciones.')
        if custom:
            if circuit_id == 'lemans_2025': st.caption('Los parámetros son editables; se conserva la geometría aproximada de Le Mans. No es un circuito validado.')
            elif is_fuji: st.caption('Los parámetros son editables; se conserva la geometría aproximada de Fuji.')
            else: st.caption('Los parámetros son editables; se conserva la geometría aproximada de Spa.')
            base_lap = st.number_input('Ritmo base (s/vuelta)', min_value=60.0, max_value=600.0, value=base_lap, step=1.0)
            energy_limit = st.number_input('Energía máxima por stint (MJ)', min_value=100.0, max_value=2000.0, value=energy_limit, step=10.0)
            energy_lap = st.number_input('Consumo en verde (MJ/vuelta)', min_value=1.0, max_value=100.0, value=energy_lap, step=1.0)
            pit_loss = st.number_input('Pérdida de pit lane (s)', min_value=0.0, max_value=180.0, value=pit_loss, step=1.0)
            amplitude = st.slider('Amplitud térmica de pista (°C)', 0.0, 20.0, 12.0, 1.0)
        duration = st.selectbox('Duración (horas)', [6, 12, 24], index=0 if circuit_id in ('spa_2025', 'fuji_2025') else 2, key='duration_'+circuit_id)
        n = st.slider('Simulaciones', 100, 2000, 100, 100)
        seed = st.number_input('Semilla', min_value=0, value=42, step=1)
        sc = st.slider('Frecuencia Safety Car (eventos/hora)', 0.0, 1.0, RaceConfig(circuit_id=circuit_id).sc_rate_per_hour, 0.01, key='sc_rate_'+circuit_id)
    with weather_section:
        st.subheader('Clima opcional')
        offset = st.slider('Desplazamiento de temperatura de pista (°C)', -15, 15, 0)
        st.caption('Desplaza la curva de pista; no es temperatura ambiente.')
        weather_enabled = st.checkbox('Clima cambiante (modelo ilustrativo)', value=False)
        weather_initial = st.selectbox('Estado inicial de pista', ['dry', 'damp', 'rain'], format_func=lambda x: {'dry':'Seco', 'damp':'Húmedo', 'rain':'Lluvia'}[x], disabled=not weather_enabled)
    with strategy_section:
        strategies = []
        for name in ('A', 'B'):
            st.subheader('Estrategia ' + name)
            compound = st.selectbox('Compuesto', ['medium', 'soft', 'hard', 'wet'], key='compound'+name)
            stints = st.selectbox('Stints por juego', [1, 2, 3], index=1, key='stints'+name)
            lift = st.slider('Lift & coast (%)', 0, 10, 0 if name == 'A' else 4, key='lift'+name)
            opportunistic = st.checkbox('Parada oportunista bajo Safety Car', key='sc'+name)
            reactive = st.checkbox('Cambio reactivo por clima', key='weather_reactive'+name, disabled=not weather_enabled)
            min_laps = st.number_input('Mínimo de vueltas estimadas para wet', min_value=0, max_value=100, value=3, step=1, key='weather_min'+name, disabled=not (weather_enabled and reactive))
            dry_minutes = st.number_input('Seco estable antes de slicks (min)', min_value=0, max_value=120, value=10, step=1, key='weather_dry'+name, disabled=not (weather_enabled and reactive))
            strategies.append({'tyre_compound': compound, 'tyre_max_stints': stints, 'lift_fraction': lift / 100, 'opportunistic_sc': opportunistic, 'weather_reactive': reactive, 'weather_min_laps': int(min_laps), 'weather_dry_stable_s': int(dry_minutes)*60})
    run = st.button('Comparar estrategias', type='primary', use_container_width=True)
    opt_n = st.slider('Escenarios por fase de optimización', 10, 100, 20, 10)
    run_opt = st.button('Buscar estrategia')
    sensitivity_n = st.slider('Escenarios por celda de sensibilidad', 10, 100, 10, 10)
    run_sensitivity = st.button('Calcular sensibilidad')

track_note = FUJI_NOTE if is_fuji else circuit.geometry_note
track_display = 'Fuji 2025 · estimación' if is_fuji else profile
if run or run_opt or run_sensitivity:
    payload = {'config': {'circuit_id': circuit_id, 'weather_enabled': weather_enabled, 'weather_initial': weather_initial, 'duration_hours': duration, 'n_simulations': n, 'seed': int(seed), 'sc_rate_per_hour': sc, 'track_mean_c': 26 + offset, 'track_amplitude_c': amplitude, 'base_lap_s': base_lap, 'stint_energy_limit_mj': energy_limit, 'energy_per_green_lap_mj': energy_lap, 'pit_lane_loss_s': pit_loss}, 'strategy_a': strategies[0], 'strategy_b': strategies[1]}
    try:
        if run_sensitivity:
            with st.spinner('Calculando escenarios pareados…'):
                cfg = RaceConfig.model_validate({**payload['config'], 'n_simulations': sensitivity_n})
                grid = sensitivity_grid(cfg, Strategy.model_validate(payload['strategy_a']), Strategy.model_validate(payload['strategy_b']))
                grid['track_display'], grid['track_note'] = track_display, track_note
                st.session_state['sensitivity'] = grid
        elif run_opt:
            with st.spinner('Buscando políticas y evaluando escenarios independientes…'):
                cfg = RaceConfig.model_validate({**payload['config'], 'n_simulations': opt_n})
                st.session_state['optimization'] = (optimize(cfg, Strategy.model_validate(payload['strategy_a'])), profile)
                st.session_state['optimization_config'] = cfg.model_dump(mode='json')
                st.session_state['optimization_track'] = {'track': track_display, 'note': track_note}
        else:
            with st.spinner('Simulando escenarios…'):
                st.session_state['comparison'] = (*run_comparison(payload, os.environ.get('STINTLAB_API_URL', 'http://127.0.0.1:8000'), timeout=120), payload, profile, {'track': track_display, 'note': track_note})
    except Exception as exc:
        st.error(f'No se pudo completar la comparación: {exc}')

saved = st.session_state.get('comparison')
if saved:
    result, mode, executed = saved[:3]
    profile_used = saved[3] if len(saved) > 3 else 'Le Mans 2025 · referencia'
    executed_track = saved[4] if len(saved) > 4 else {'track': profile_used, 'note': get_circuit(executed['config'].get('circuit_id', 'lemans_2025')).geometry_note}
    report = build_report('comparison', executed['config'], {'a': executed['strategy_a'], 'b': executed['strategy_b']}, result)
    report['metadata'] = executed_track
    status, export_json, export_csv = st.columns([3, 1, 1])
    status.caption(f"{executed_track['track']}  /  {len(result['a'])} escenarios  /  semilla {executed['config']['seed']}  /  {'API · guardado' if mode == 'api' else 'LOCAL · sin guardar'}")
    export_json.download_button('Descargar comparación JSON', report_json(report), file_name='stintlab_comparacion.json', mime='application/json')
    export_csv.download_button('Descargar comparación CSV', report_csv(report).encode('utf-8-sig'), file_name='stintlab_comparacion.csv', mime='text/csv')
    kpi = display_kpis(result)
    columns = st.columns(4)
    with columns[0].container(border=True): st.metric('ESTRATEGIA LÍDER', kpi['leader'])
    with columns[1].container(border=True): st.metric('VICTORIAS NETAS / WIN RATE', f"{kpi['net_wins']} / {kpi['win_rate']:.0%}" if kpi['win_rate'] is not None else '0 / —')
    with columns[2].container(border=True): st.metric('DELTA MEDIANO · A − B', f"{kpi['median_delta_s']:+.1f} s" if kpi['median_delta_s'] is not None else '—', help='Solo pares con igual número de vueltas; negativo favorece A.')
    with columns[3].container(border=True): st.metric('AHORRO MEDIO RECARGA', f"{kpi['mean_refuel_saved_s']:.1f} s", help='Promedio por coche simulado; comparación de recarga en la misma parada.')
    if 'Fuji' in executed_track['track']: st.warning(executed_track['note'])
else:
    for col, label in zip(st.columns(4), ('ESTRATEGIA LÍDER', 'VICTORIAS NETAS / WIN RATE', 'DELTA MEDIANO · A − B', 'AHORRO MEDIO RECARGA')):
        with col.container(border=True): st.metric(label, '—')
    st.caption('LISTO PARA SIMULAR  /  Configura el escenario y compara las estrategias.')

comparison_tab, optimization_tab, sensitivity_tab, detail_tab = st.tabs(['Comparación A/B', 'Optimizador', 'Sensibilidad', 'Detalle de paradas / Clima'])
with comparison_tab:
    if not saved:
        st.info('Configura el escenario y compara u optimiza las estrategias.')
    else:
        summary = results_summary(result)
        diag = comparison_diagnostics(result, [executed['strategy_a'], executed['strategy_b']])
        st.caption(f"VICTORIAS A {summary['a_wins']}   /   VICTORIAS B {summary['b_wins']}   /   EMPATES {summary['ties']}")
        rep = result.get('representative')
        with st.container(border=True):
            if rep:
                trace_a, trace_b = rep['a'], rep['b']
                count = min(len(trace_a), len(trace_b))
                delta = np.cumsum([r['lap_time_s'] for r in trace_a[:count]]) - np.cumsum([r['lap_time_s'] for r in trace_b[:count]])
                fig = go.Figure(go.Scatter(x=list(range(1,count+1)), y=delta, name='A − B', line={'color':BLUE}))
                fig.update_layout(title=f"Diferencia acumulada · escenario representativo {rep['scenario_index'] + 1}", xaxis_title='Vueltas completadas por ambos', yaxis_title='A − B (s)')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
                st.caption('Una trayectoria representativa, no la mediana de todas las simulaciones. Negativo favorece A; se comparan cruces de la misma vuelta.')
            else:
                st.info('No hay trayectoria representativa disponible.')
        left, right = st.columns(2)
        with left.container(border=True):
            st.caption('ENERGÍA VIRTUAL / ESCENARIO REPRESENTATIVO')
            if rep:
                fig = go.Figure()
                for label,color in [('a',BLUE),('b',WHITE)]:
                    trace=rep[label]
                    fig.add_trace(go.Scatter(x=[r['lap'] for r in trace], y=[r['energy_mj'] for r in trace], name=label.upper(), line={'color':color}))
                fig.add_hline(y=0,line_color=AMBER,line_dash='dot')
                fig.update_layout(xaxis_title='Vuelta',yaxis_title='Energía (MJ)')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        with right.container(border=True):
            st.caption('MATRIZ COMPARATIVA / MEDIAS POR ESCENARIO')
            st.dataframe(comparison_matrix(result), hide_index=True, use_container_width=True,
                         column_config={'A':st.column_config.NumberColumn(format='%.2f'), 'B':st.column_config.NumberColumn(format='%.2f'), 'B − A':st.column_config.NumberColumn(format='%+.2f')})
            st.caption('El ahorro de recarga compara la misma parada con llenar el depósito; no simula el resto de la carrera.')
        with st.expander('Distribución de tiempos para igual distancia'):
            laps = common_laps(result)
            if laps:
                chosen = st.selectbox('Comparar tiempos para vueltas completadas', laps, index=len(laps)-1)
                fig = go.Figure()
                for label, color in [('a', BLUE), ('b', WHITE)]:
                    fig.add_histogram(x=[r['finish_s']/3600 for r in result[label] if r['laps']==chosen], name=label.upper(), opacity=.65, marker_color=color)
                fig.update_layout(barmode='overlay', title=f'Tiempo final · {chosen} vueltas', xaxis_title='Tiempo (h)', yaxis_title='Frecuencia')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
            else: st.warning('Las estrategias no comparten una distancia final en estos escenarios.')

with optimization_tab:
    if 'optimization' not in st.session_state:
        st.info('Ejecuta Buscar estrategia desde la barra lateral.')
    else:
        recommendation, opt_profile = st.session_state['optimization']
        st.subheader('Estrategia recomendada')
        st.write(recommendation['explanation'])
        opt_track = st.session_state.get('optimization_track', {'track': opt_profile, 'note': ''})
        if 'Fuji' in opt_track['track']: st.warning(opt_track['note'])
        st.caption(f"Perfil: {opt_track['track']} · {recommendation['n_candidates']} políticas · búsqueda {recommendation['search_seed']} · evaluación {recommendation['evaluation_seed']}. Cálculo local, sin guardar.")
        st.warning(recommendation['warning'])
        if 'optimization_config' in st.session_state:
            report = build_report('optimization', st.session_state['optimization_config'], {'baseline': recommendation['baseline'], 'recommended': recommendation['recommended']}, recommendation)
            report['metadata'] = opt_track
            st.download_button('Descargar optimización JSON', report_json(report), file_name='stintlab_optimizacion.json', mime='application/json')
            st.download_button('Descargar optimización CSV', report_csv(report).encode('utf-8-sig'), file_name='stintlab_optimizacion.csv', mime='text/csv')
        else: st.info('Repite la optimización para poder exportar su configuración completa.')
        with st.expander('Detalle de la búsqueda'):
            st.dataframe([{'Política': str(r['strategy']), 'Victorias': r['search']['wins'], 'Derrotas': r['search']['losses'], 'Δ vueltas': r['search']['mean_lap_delta'], 'Déficit': r['search']['deficit_rate']} for r in recommendation['ranking']], use_container_width=True)

with sensitivity_tab:
    if 'sensitivity' not in st.session_state:
        st.info('Ejecuta Calcular sensibilidad desde la barra lateral.')
    else:
        sensitivity = st.session_state['sensitivity']
        st.subheader('Lift / Safety Car')
        st.warning(f"Modelo ilustrativo; {sensitivity['config']['n_simulations']} escenarios por celda. Con pocas muestras el resultado puede cambiar; no es una probabilidad real.")
        if 'Fuji' in sensitivity.get('track_display', ''): st.warning(sensitivity['track_note'])
        fig = go.Figure(go.Heatmap(x=[100*x for x in sensitivity['lifts']], y=sensitivity['sc_rates'], z=sensitivity['net_win_fraction'], zmin=-1, zmax=1, colorscale=[[0,'#596779'],[.5,'#121821'],[1,BLUE]], colorbar_title='Victorias netas B'))
        fig.update_layout(xaxis_title='Lift de B (%)', yaxis_title='Frecuencia SC (eventos/h)', title='(Victorias B − victorias A) / escenarios')
        st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        st.caption('A es el baseline fijo; solo cambia el lift de B. Positivo favorece B; cero incluye empates.')

with detail_tab:
    if not saved or not result.get('representative'):
        st.info('Ejecuta una comparación para ver paradas, energía y clima.')
    else:
        hours = np.linspace(0, executed['config']['duration_hours'], 145)
        effective_config = RaceConfig.model_validate(executed['config'])
        temps = [track_temperature(h*3600, mean_c=effective_config.track_mean_c, amplitude_c=effective_config.track_amplitude_c, peak_hour=effective_config.temperature_peak_local_hour, start_hour=effective_config.start_local_hour) for h in hours]
        fig = go.Figure(go.Scatter(x=hours, y=temps, name='Pista', line={'color': BLUE}))
        for label, strategy in zip(('A','B'), (executed['strategy_a'], executed['strategy_b'])):
            _, _, optimum, window = TYRES[strategy['tyre_compound']]
            fig.add_hrect(y0=optimum-window, y1=optimum+window, fillcolor=BLUE if label=='A' else WHITE, opacity=.08, line_width=0, annotation_text='Ventana inicial '+label)
        fig.update_layout(title='Temperatura / ventanas de agarre', xaxis_title='Horas desde la salida', yaxis_title='Temperatura (°C)')
        st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        rep = result['representative']
        st.caption(f"Escenario representativo: {rep['scenario_index'] + 1}. Seleccionado por vueltas y tiempo medianos de A.")
        for label in ('a','b'):
            trace = rep[label]
            car = result[label][rep['scenario_index']]
            st.subheader('Coche ' + label.upper())
            changes = [p for p in car['pits'] if p.get('weather_change')]
            if changes: st.write('Cambios por clima: ' + ', '.join(f"vuelta {p['after_lap']}: {p['tyre_from']} → {p['tyre_to']}" for p in changes))
            if car['pits']:
                pit = car['pits'][-1]
                st.caption(f"Última parada · vuelta {pit['after_lap']} · recarga {pit.get('refill_mj', 0):.1f} MJ · parcial {'sí' if pit.get('partial') else 'no'} · ahorro {pit.get('refuel_time_saved_s', 0):.1f} s")
            fig = make_subplots(specs=[[{'secondary_y': True}]])
            fig.add_trace(go.Scatter(x=[x['lap'] for x in trace], y=[x['lap_time_s'] for x in trace], name='Ritmo (s)', line={'color':WHITE}), secondary_y=False)
            fig.add_trace(go.Scatter(x=[x['lap'] for x in trace], y=[x['tyre_age_laps'] for x in trace], name='Edad neumático', line={'color':BLUE}), secondary_y=True)
            for pit in car['pits']: fig.add_vline(x=pit['after_lap'], line_dash='dot', line_color=MUTED)
            fig.update_layout(title=f'Ritmo / neumáticos / paradas · {label.upper()}', xaxis_title='Vuelta')
            st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
            fig = go.Figure(go.Scatter(x=[x['lap'] for x in trace], y=[x['energy_mj'] for x in trace], name='Energía', line={'color':BLUE}))
            fig.add_hline(y=executed['config'].get('stint_energy_limit_mj', 896), line_dash='dash', line_color=MUTED, annotation_text='Capacidad (MJ)')
            fig.add_hline(y=0, line_dash='dot', line_color=AMBER, annotation_text='Cero')
            fig.update_layout(title=f'Energía virtual · {label.upper()}', xaxis_title='Vuelta', yaxis_title='MJ')
            st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        with st.expander('Datos de la trayectoria'):
            st.dataframe(rep['a'], use_container_width=True)

with st.expander('Supuestos y límites'):
    st.write('Resultados ilustrativos: no representan una parrilla completa ni validación reglamentaria FIA. Los eventos, tráfico, degradación y energía son aproximaciones. Las victorias son entre A y B; el delta mediano usa únicamente pares con igual número de vueltas.')
    st.write('El clima y el cambio de compuesto son modelos simplificados. El ahorro de recarga compara la misma parada frente a llenar, sin simular una carrera contrafactual.')
    st.write(FUJI_NOTE)
