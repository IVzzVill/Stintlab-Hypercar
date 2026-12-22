"""Pit-wall dashboard for paired strategy exploration."""
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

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
        st.subheader('Circuit & Monte Carlo')
        profile = st.selectbox('Circuit profile', ['Le Mans 2025 · reference', 'Spa 2025 · reference', 'Fuji 2025 · estimate', 'Custom scenario'])
        custom = profile == 'Custom scenario'
        custom_base = st.selectbox('Reference geometry', ['Le Mans', 'Spa', 'Fuji 2025 · estimate']) if custom else None
        is_fuji = profile == 'Fuji 2025 · estimate' or custom_base == 'Fuji 2025 · estimate'
        circuit_id = 'fuji_2025' if is_fuji else 'spa_2025' if profile == 'Spa 2025 · reference' or custom_base == 'Spa' else 'lemans_2025'
        circuit = get_circuit(circuit_id)
        base_lap, energy_limit, energy_lap, pit_loss, amplitude = circuit.base_lap_s, circuit.energy_limit_mj, circuit.energy_per_lap_mj, circuit.pit_lane_loss_s, 12.0
        if is_fuji:
            st.warning(FUJI_NOTE)
        elif circuit_id == 'spa_2025':
            st.caption('Spa: published length and BoP; sectors, pace and pit stops are approximations.')
        if custom:
            if circuit_id == 'lemans_2025': st.caption('Parameters are editable; approximate Le Mans geometry is retained. This is not a validated circuit.')
            elif is_fuji: st.caption('Parameters are editable; approximate Fuji geometry is retained.')
            else: st.caption('Parameters are editable; approximate Spa geometry is retained.')
            base_lap = st.number_input('Base lap time (s/lap)', min_value=60.0, max_value=600.0, value=base_lap, step=1.0)
            energy_limit = st.number_input('Maximum stint energy (MJ)', min_value=100.0, max_value=2000.0, value=energy_limit, step=10.0)
            energy_lap = st.number_input('Green-flag consumption (MJ/lap)', min_value=1.0, max_value=100.0, value=energy_lap, step=1.0)
            pit_loss = st.number_input('Pit lane loss (s)', min_value=0.0, max_value=180.0, value=pit_loss, step=1.0)
            amplitude = st.slider('Track temperature amplitude (°C)', 0.0, 20.0, 12.0, 1.0)
        duration = st.selectbox('Duration (hours)', [6, 12, 24], index=0 if circuit_id in ('spa_2025', 'fuji_2025') else 2, key='duration_'+circuit_id)
        n = st.slider('Simulations', 100, 2000, 100, 100)
        seed = st.number_input('Seed', min_value=0, value=42, step=1)
        sc = st.slider('Safety Car frequency (events/hour)', 0.0, 1.0, RaceConfig(circuit_id=circuit_id).sc_rate_per_hour, 0.01, key='sc_rate_'+circuit_id)
    with weather_section:
        st.subheader('Optional weather')
        offset = st.slider('Track temperature offset (°C)', -15, 15, 0)
        st.caption('Shifts the track temperature curve; this is not ambient temperature.')
        weather_enabled = st.checkbox('Changing weather (illustrative model)', value=False)
        weather_initial = st.selectbox('Initial track state', ['dry', 'damp', 'rain'], format_func=lambda x: {'dry':'Dry', 'damp':'Damp', 'rain':'Rain'}[x], disabled=not weather_enabled)
    with strategy_section:
        strategies = []
        for name in ('A', 'B'):
            st.subheader('Strategy ' + name)
            compound = st.selectbox('Compound', ['medium', 'soft', 'hard', 'wet'], key='compound'+name)
            stints = st.selectbox('Stints per tyre set', [1, 2, 3], index=1, key='stints'+name)
            lift = st.slider('Lift & coast (%)', 0, 10, 0 if name == 'A' else 4, key='lift'+name)
            opportunistic = st.checkbox('Opportunistic Safety Car pit stop', key='sc'+name)
            reactive = st.checkbox('Weather-reactive tyre changes', key='weather_reactive'+name, disabled=not weather_enabled)
            min_laps = st.number_input('Minimum estimated laps for wets', min_value=0, max_value=100, value=3, step=1, key='weather_min'+name, disabled=not (weather_enabled and reactive))
            dry_minutes = st.number_input('Stable dry period before slicks (min)', min_value=0, max_value=120, value=10, step=1, key='weather_dry'+name, disabled=not (weather_enabled and reactive))
            strategies.append({'tyre_compound': compound, 'tyre_max_stints': stints, 'lift_fraction': lift / 100, 'opportunistic_sc': opportunistic, 'weather_reactive': reactive, 'weather_min_laps': int(min_laps), 'weather_dry_stable_s': int(dry_minutes)*60})
    run = st.button('Compare strategies', type='primary', use_container_width=True)
    opt_n = st.slider('Scenarios per optimisation phase', 10, 100, 20, 10)
    run_opt = st.button('Find strategy')
    sensitivity_n = st.slider('Scenarios per sensitivity cell', 10, 100, 10, 10)
    run_sensitivity = st.button('Calculate sensitivity')

track_note = FUJI_NOTE if is_fuji else circuit.geometry_note
track_display = 'Fuji 2025 · estimate' if is_fuji else profile
if run or run_opt or run_sensitivity:
    payload = {'config': {'circuit_id': circuit_id, 'weather_enabled': weather_enabled, 'weather_initial': weather_initial, 'duration_hours': duration, 'n_simulations': n, 'seed': int(seed), 'sc_rate_per_hour': sc, 'track_mean_c': 26 + offset, 'track_amplitude_c': amplitude, 'base_lap_s': base_lap, 'stint_energy_limit_mj': energy_limit, 'energy_per_green_lap_mj': energy_lap, 'pit_lane_loss_s': pit_loss}, 'strategy_a': strategies[0], 'strategy_b': strategies[1]}
    try:
        if run_sensitivity:
            with st.spinner('Calculating paired scenarios…'):
                cfg = RaceConfig.model_validate({**payload['config'], 'n_simulations': sensitivity_n})
                grid = sensitivity_grid(cfg, Strategy.model_validate(payload['strategy_a']), Strategy.model_validate(payload['strategy_b']))
                grid['track_display'], grid['track_note'] = track_display, track_note
                st.session_state['sensitivity'] = grid
        elif run_opt:
            with st.spinner('Searching policies and evaluating independent scenarios…'):
                cfg = RaceConfig.model_validate({**payload['config'], 'n_simulations': opt_n})
                st.session_state['optimization'] = (optimize(cfg, Strategy.model_validate(payload['strategy_a'])), profile)
                st.session_state['optimization_config'] = cfg.model_dump(mode='json')
                st.session_state['optimization_track'] = {'track': track_display, 'note': track_note}
        else:
            with st.spinner('Simulating scenarios…'):
                st.session_state['comparison'] = (*run_comparison(payload, os.environ.get('STINTLAB_API_URL', 'http://127.0.0.1:8000'), timeout=120), payload, profile, {'track': track_display, 'note': track_note})
    except Exception:
        st.error('Could not complete the request. Check the configuration and try again.')

saved = st.session_state.get('comparison')
if saved:
    result, mode, executed = saved[:3]
    profile_used = saved[3] if len(saved) > 3 else 'Le Mans 2025 · reference'
    executed_track = saved[4] if len(saved) > 4 else {'track': profile_used, 'note': get_circuit(executed['config'].get('circuit_id', 'lemans_2025')).geometry_note}
    report = build_report('comparison', executed['config'], {'a': executed['strategy_a'], 'b': executed['strategy_b']}, result)
    report['metadata'] = executed_track
    status, export_json, export_csv = st.columns([3, 1, 1])
    status.caption(f"{executed_track['track']}  /  {len(result['a'])} scenarios  /  seed {executed['config']['seed']}  /  {'API · saved' if mode == 'api' else 'LOCAL · not saved'}")
    export_json.download_button('Download comparison JSON', report_json(report), file_name='stintlab_comparacion.json', mime='application/json')
    export_csv.download_button('Download comparison CSV', report_csv(report).encode('utf-8-sig'), file_name='stintlab_comparacion.csv', mime='text/csv')
    kpi = display_kpis(result)
    columns = st.columns(4)
    with columns[0].container(border=True): st.metric('LEADING STRATEGY', kpi['leader'])
    with columns[1].container(border=True): st.metric('NET WINS / WIN RATE', f"{kpi['net_wins']} / {kpi['win_rate']:.0%}" if kpi['win_rate'] is not None else '0 / —')
    with columns[2].container(border=True): st.metric('MEDIAN DELTA · A − B', f"{kpi['median_delta_s']:+.1f} s" if kpi['median_delta_s'] is not None else '—', help='Only pairs with equal lap counts; negative favours A.')
    with columns[3].container(border=True): st.metric('MEAN REFUELLING SAVING', f"{kpi['mean_refuel_saved_s']:.1f} s", help='Average per simulated car; refuelling comparison at the same stop.')
    if 'Fuji' in executed_track['track']: st.warning(executed_track['note'])
else:
    for col, label in zip(st.columns(4), ('LEADING STRATEGY', 'NET WINS / WIN RATE', 'MEDIAN DELTA · A − B', 'MEAN REFUELLING SAVING')):
        with col.container(border=True): st.metric(label, '—')
    st.caption('READY TO SIMULATE  /  Configure the scenario and compare strategies.')

comparison_tab, optimization_tab, sensitivity_tab, detail_tab = st.tabs(['A/B comparison', 'Optimiser', 'Sensitivity', 'Pit stops / Weather'])
with comparison_tab:
    if not saved:
        st.info('Configure a scenario and compare or optimise strategies.')
    else:
        summary = results_summary(result)
        diag = comparison_diagnostics(result, [executed['strategy_a'], executed['strategy_b']])
        st.caption(f"A WINS {summary['a_wins']}   /   B WINS {summary['b_wins']}   /   TIES {summary['ties']}")
        rep = result.get('representative')
        with st.container(border=True):
            if rep:
                trace_a, trace_b = rep['a'], rep['b']
                count = min(len(trace_a), len(trace_b))
                delta = np.cumsum([r['lap_time_s'] for r in trace_a[:count]]) - np.cumsum([r['lap_time_s'] for r in trace_b[:count]])
                fig = go.Figure(go.Scatter(x=list(range(1,count+1)), y=delta, name='A − B', line={'color':BLUE}))
                fig.update_layout(title=f"Cumulative gap · representative scenario {rep['scenario_index'] + 1}", xaxis_title='Laps completed by both', yaxis_title='A − B (s)')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
                st.caption('One representative trace, not the median of all simulations. Negative favours A; lap crossings are compared at the same lap.')
            else:
                st.info('No representative trace available.')
        left, right = st.columns(2)
        with left.container(border=True):
            st.caption('VIRTUAL ENERGY / REPRESENTATIVE SCENARIO')
            if rep:
                fig = go.Figure()
                for label,color in [('a',BLUE),('b',WHITE)]:
                    trace=rep[label]
                    fig.add_trace(go.Scatter(x=[r['lap'] for r in trace], y=[r['energy_mj'] for r in trace], name=label.upper(), line={'color':color}))
                fig.add_hline(y=0,line_color=AMBER,line_dash='dot')
                fig.update_layout(xaxis_title='Lap',yaxis_title='Energy (MJ)')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        with right.container(border=True):
            st.caption('COMPARISON MATRIX / SCENARIO MEANS')
            st.dataframe(comparison_matrix(result), hide_index=True, use_container_width=True,
                         column_config={'A':st.column_config.NumberColumn(format='%.2f'), 'B':st.column_config.NumberColumn(format='%.2f'), 'B − A':st.column_config.NumberColumn(format='%+.2f')})
            st.caption('Refuelling savings compare the same stop against a full fill; the rest of the race is not re-simulated.')
        with st.expander('Time distribution at equal distance'):
            laps = common_laps(result)
            if laps:
                chosen = st.selectbox('Compare times for completed laps', laps, index=len(laps)-1)
                fig = go.Figure()
                for label, color in [('a', BLUE), ('b', WHITE)]:
                    fig.add_histogram(x=[r['finish_s']/3600 for r in result[label] if r['laps']==chosen], name=label.upper(), opacity=.65, marker_color=color)
                fig.update_layout(barmode='overlay', title=f'Finish time · {chosen} laps', xaxis_title='Time (h)', yaxis_title='Frequency')
                st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
            else: st.warning('The strategies have no shared finishing distance in these scenarios.')

with optimization_tab:
    if 'optimization' not in st.session_state:
        st.info('Run Find strategy from the sidebar.')
    else:
        recommendation, opt_profile = st.session_state['optimization']
        st.subheader('Recommended strategy')
        st.write(recommendation['explanation'])
        opt_track = st.session_state.get('optimization_track', {'track': opt_profile, 'note': ''})
        if 'Fuji' in opt_track['track']: st.warning(opt_track['note'])
        st.caption(f"Profile: {opt_track['track']} · {recommendation['n_candidates']} policies · search {recommendation['search_seed']} · evaluation {recommendation['evaluation_seed']}. Local calculation, not saved.")
        st.warning(recommendation['warning'])
        if 'optimization_config' in st.session_state:
            report = build_report('optimization', st.session_state['optimization_config'], {'baseline': recommendation['baseline'], 'recommended': recommendation['recommended']}, recommendation)
            report['metadata'] = opt_track
            st.download_button('Download optimisation JSON', report_json(report), file_name='stintlab_optimizacion.json', mime='application/json')
            st.download_button('Download optimisation CSV', report_csv(report).encode('utf-8-sig'), file_name='stintlab_optimizacion.csv', mime='text/csv')
        else: st.info('Rerun optimisation to export its full configuration.')
        with st.expander('Search details'):
            st.dataframe([{'Policy': str(r['strategy']), 'Wins': r['search']['wins'], 'Losses': r['search']['losses'], 'Δ laps': r['search']['mean_lap_delta'], 'Deficit': r['search']['deficit_rate']} for r in recommendation['ranking']], use_container_width=True)

with sensitivity_tab:
    if 'sensitivity' not in st.session_state:
        st.info('Run Calculate sensitivity from the sidebar.')
    else:
        sensitivity = st.session_state['sensitivity']
        st.subheader('Lift / Safety Car')
        st.warning(f"Illustrative model; {sensitivity['config']['n_simulations']} scenarios per cell. Small samples can change the result; this is not a real-world probability.")
        if 'Fuji' in sensitivity.get('track_display', ''): st.warning(sensitivity['track_note'])
        fig = go.Figure(go.Heatmap(x=[100*x for x in sensitivity['lifts']], y=sensitivity['sc_rates'], z=sensitivity['net_win_fraction'], zmin=-1, zmax=1, colorscale=[[0,'#596779'],[.5,'#121821'],[1,BLUE]], colorbar_title='Wins netas B'))
        fig.update_layout(xaxis_title='B lift (%)', yaxis_title='SC frequency (events/h)', title='(B wins − A wins) / scenarios')
        st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        st.caption('A is the fixed baseline; only B lift changes. Positive favours B; zero includes ties.')

with detail_tab:
    if not saved or not result.get('representative'):
        st.info('Run a comparison to see pit stops, energy and weather.')
    else:
        hours = np.linspace(0, executed['config']['duration_hours'], 145)
        effective_config = RaceConfig.model_validate(executed['config'])
        temps = [track_temperature(h*3600, mean_c=effective_config.track_mean_c, amplitude_c=effective_config.track_amplitude_c, peak_hour=effective_config.temperature_peak_local_hour, start_hour=effective_config.start_local_hour) for h in hours]
        fig = go.Figure(go.Scatter(x=hours, y=temps, name='Track', line={'color': BLUE}))
        for label, strategy in zip(('A','B'), (executed['strategy_a'], executed['strategy_b'])):
            _, _, optimum, window = TYRES[strategy['tyre_compound']]
            fig.add_hrect(y0=optimum-window, y1=optimum+window, fillcolor=BLUE if label=='A' else WHITE, opacity=.08, line_width=0, annotation_text='Initial window '+label)
        fig.update_layout(title='Temperature / grip windows', xaxis_title='Hours since start', yaxis_title='Temperature (°C)')
        st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        rep = result['representative']
        st.caption(f"Representative scenario: {rep['scenario_index'] + 1}. Selected by A median laps and time.")
        for label in ('a','b'):
            trace = rep[label]
            car = result[label][rep['scenario_index']]
            st.subheader('Car ' + label.upper())
            changes = [p for p in car['pits'] if p.get('weather_change')]
            if changes: st.write('Weather-driven changes: ' + ', '.join(f"lap {p['after_lap']}: {p['tyre_from']} → {p['tyre_to']}" for p in changes))
            if car['pits']:
                pit = car['pits'][-1]
                st.caption(f"Last stop · lap {pit['after_lap']} · refill {pit.get('refill_mj', 0):.1f} MJ · partial {'yes' if pit.get('partial') else 'no'} · saved {pit.get('refuel_time_saved_s', 0):.1f} s")
            fig = make_subplots(specs=[[{'secondary_y': True}]])
            fig.add_trace(go.Scatter(x=[x['lap'] for x in trace], y=[x['lap_time_s'] for x in trace], name='Pace (s)', line={'color':WHITE}), secondary_y=False)
            fig.add_trace(go.Scatter(x=[x['lap'] for x in trace], y=[x['tyre_age_laps'] for x in trace], name='Tyre age', line={'color':BLUE}), secondary_y=True)
            for pit in car['pits']: fig.add_vline(x=pit['after_lap'], line_dash='dot', line_color=MUTED)
            fig.update_layout(title=f'Pace / tyres / pit stops · {label.upper()}', xaxis_title='Lap')
            st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
            fig = go.Figure(go.Scatter(x=[x['lap'] for x in trace], y=[x['energy_mj'] for x in trace], name='Energy', line={'color':BLUE}))
            fig.add_hline(y=executed['config'].get('stint_energy_limit_mj', 896), line_dash='dash', line_color=MUTED, annotation_text='Capacity (MJ)')
            fig.add_hline(y=0, line_dash='dot', line_color=AMBER, annotation_text='Zero')
            fig.update_layout(title=f'Virtual energy · {label.upper()}', xaxis_title='Lap', yaxis_title='MJ')
            st.plotly_chart(apply_plot_theme(fig), use_container_width=True)
        with st.expander('Trace data'):
            st.dataframe(rep['a'], use_container_width=True)

with st.expander('Assumptions and limits'):
    st.write('Illustrative results do not represent a full grid or FIA regulatory validation. Events, traffic, degradation and energy are approximations. Wins compare A and B; median delta uses pairs with equal lap counts only.')
    st.write('Weather and tyre changes are simplified. Refuelling savings compare the same stop against a full fill without simulating a counterfactual race.')
    st.write(FUJI_NOTE)

st.caption('StintLab Hypercar is an independent, non-commercial portfolio project. It is not affiliated with or endorsed by the FIA, WEC, any manufacturer, or any circuit.')
