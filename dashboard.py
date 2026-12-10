import os
import time
from decimal import Decimal

import pandas as pd
import streamlit as st
from agent import connect, load_config, seed, rank_models, routing_scores, invoke, log_attempt

# The database is the model catalog for this dashboard.
PROVIDERS = {
    'OpenAI': ('openai/', 'OPENAI_API_KEY'),
    'Google': ('gemini/', 'GEMINI_API_KEY'),
    'Anthropic': ('anthropic/', 'ANTHROPIC_API_KEY'),
}


def query(db, sql, params=()):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()
    db.commit()
    return rows


def change(db, sql, params=()):
    try:
        with db.cursor() as cursor:
            cursor.execute(sql, params)
            affected = cursor.rowcount
        db.commit()
        return affected
    except Exception:
        db.rollback()
        raise


def catalog(db):
    return query(db, 'SELECT * FROM Model_Performance ORDER BY model_id')


def eligible(models, demo):
    return [m for m in models if m['provider_name'] in PROVIDERS and
            (demo or os.getenv(PROVIDERS[m['provider_name']][1]))]


def execute_route(db, ranked, scores, prompt, goal, demo, forced, manual, explore):
    # Reuse the existing agent's scoring, API invocation and transactional logging.
    trace = [f"Objective: {goal} | Mode: {'SIMULATION' if demo else 'LIVE'}"]
    for i, (m, cost, latency, reliability) in enumerate(ranked, 1):
        trace.append(f"{i}. {m['model_name']} | score {scores[m['model_id']]:.4f}")
    reason = 'Manual selection' if manual else 'Fewest attempts, then score' if explore else 'Lowest weighted score'
    trace.append(f"Initial selection: {ranked[0][0]['model_name']} ({reason})")
    for index, (m, _, _, _) in enumerate(ranked):
        trace.append(f"Trying {m['model_name']}")
        start = time.perf_counter()
        try:
            if forced and demo:
                time.sleep(0.1)
                answer, tokens, status = ('', 0, 503) if index == 0 else ('[SIMULATED FALLBACK] ' + prompt, 40, 200)
            else:
                answer, tokens, status = invoke(m, prompt, demo)
        except Exception as exc:
            answer, tokens = '', 0
            status = getattr(exc, 'status_code', None)
            status = status if isinstance(status, int) else 500
            trace.append(f'Provider error: {type(exc).__name__}')
        latency = round((time.perf_counter() - start) * 1000)
        log_attempt(db, m['model_id'], len(prompt.split()), tokens, latency, status)
        trace.append(f'Logged HTTP/status {status}, {tokens} tokens, {latency} ms')
        if 200 <= status < 300:
            return True, answer, trace
        if index + 1 < len(ranked):
            trace.append('Trying next available model.')
    return False, '', trace


def notify(message):
    st.session_state['gateway_notice'] = (mode, message)
    st.rerun()


def show_error(exc):
    db.rollback()
    if getattr(exc, 'errno', None) == 1062:
        st.error('That provider and model already exist.')
    elif getattr(exc, 'errno', None) == 1451:
        st.error('This model has request history and cannot be removed.')
    else:
        st.error(f'Operation failed: {type(exc).__name__}. Check database permissions and configuration.')


def gateway_page(db):
    models = eligible(catalog(db), demo)
    choices = {m['model_id']: m['model_name'] for m in models}
    selected = st.selectbox('Model selection', [None] + list(choices),
                            format_func=lambda v: 'Automatic routing' if v is None else choices[v], key=f'model_{mode}')
    prompt = st.text_area('Prompt', 'Explain what a primary key is in two sentences.')
    goal = st.selectbox('Routing objective', ['balanced', 'cheap', 'fast', 'reliable'], disabled=selected is not None)
    explore = st.checkbox('Explore under-tested models', disabled=selected is not None) if selected is None else False
    forced = st.checkbox('Demonstrate forced fallback') if demo and selected is None else False
    ranked = rank_models(models, goal, len(prompt.split()))
    scores = routing_scores(ranked, goal)
    if explore:
        ranked.sort(key=lambda x: x[0]['attempts'])
    if selected is not None:
        ranked = [x for x in ranked if x[0]['model_id'] == selected]
        st.caption('Manual selection creates real request records in Live API mode; no fallback is performed.')
    st.subheader('Routing preview')
    if ranked:
        st.write('Initial selection:', ranked[0][0]['model_name'])
        st.dataframe(pd.DataFrame([
            {'Model': m['model_name'], 'Score': round(scores[m['model_id']], 4),
             'Estimated cost ($)': f'{cost:.8f}', 'Latency (ms)': round(latency),
             'Reliability (%)': round(reliability * 100, 1), 'Attempts': m['attempts']}
            for m, cost, latency, reliability in ranked]), hide_index=True)
    else:
        st.warning('No eligible models. Register models and configure provider API keys for live mode.')
    if st.button('Send request', type='primary', disabled=not prompt.strip() or not ranked or (forced and len(ranked) < 2)):
        try:
            with st.spinner('Executing and recording request...'):
                result = execute_route(db, ranked, scores, prompt, goal, demo, forced, selected is not None, explore)
            st.session_state[f'last_run_{mode}'] = result
        except Exception as exc:
            st.session_state.pop(f'last_run_{mode}', None)
            show_error(exc)
    last = st.session_state.get(f'last_run_{mode}')
    if last:
        ok, answer, trace = last
        st.subheader('Last response')
        if ok:
            st.success('Request succeeded')
            st.write(answer or '(No text returned)')
        else:
            st.error('All selected attempts failed.')
        with st.expander('Execution trace', expanded=True):
            st.code('\n'.join(trace), language='text')
    performance_page(db)


def performance_page(db):
    models = catalog(db)
    totals = query(db, '''SELECT COUNT(*) AS attempts,
        SUM(CASE WHEN status_code BETWEEN 200 AND 299 THEN 1 ELSE 0 END) AS successes,
        AVG(CASE WHEN status_code BETWEEN 200 AND 299 THEN latency_ms END) AS latency
        FROM Performance_Metrics''')[0]
    n = int(totals['attempts'] or 0)
    cols = st.columns(4)
    cols[0].metric('Provider attempts', n)
    cols[1].metric('Success rate', f"{float(totals['successes'] or 0)/n:.1%}" if n else '—')
    cols[2].metric('Mean successful latency', f"{float(totals['latency']):.0f} ms" if totals['latency'] is not None else '—')
    cols[3].metric('Estimated total cost', f"${sum(float(m['estimated_cost'] or 0) for m in models):.8f}")
    st.caption('Costs are blended estimates using current catalog prices, not actual invoices.')
    st.subheader('Model performance')
    if not models:
        st.info('Register a model to begin.')
        return
    frame = pd.DataFrame(models)
    for col in ['cost_per_million_tokens', 'success_rate', 'avg_latency_ms', 'avg_tokens', 'estimated_cost']:
        frame[col] = pd.to_numeric(frame[col], errors='coerce')
    st.dataframe(frame, hide_index=True)
    observed = frame[frame['attempts'] > 0].set_index('model_name')
    left, right = st.columns(2)
    with left:
        st.write('Average successful latency (ms)')
        if observed['avg_latency_ms'].notna().any():
            st.bar_chart(observed['avg_latency_ms'].dropna())
    with right:
        st.write('Observed success rate (%)')
        if not observed.empty:
            st.bar_chart(observed['success_rate'] * 100)
    st.download_button('Download model performance CSV', frame.to_csv(index=False), 'model_performance.csv', 'text/csv')


def models_page(db):
    st.subheader('Register an AI model')
    st.caption('Use the exact LiteLLM model identifier. Registration does not verify provider access or billing.')
    with st.form(f'add_model_{mode}', clear_on_submit=True):
        provider = st.selectbox('Provider', list(PROVIDERS))
        name = st.text_input('Model identifier', placeholder='openai/gpt-4o-mini')
        cost = st.number_input('Estimated cost per million tokens ($)', min_value=0.0, max_value=999999.999999, value=0.5, step=0.01, format='%.6f')
        if st.form_submit_button('Add model'):
            name = name.strip()
            prefix = PROVIDERS[provider][0]
            if not name.startswith(prefix) or not name[len(prefix):].strip() or len(name) > 100 or any(c.isspace() for c in name):
                st.error(f'Enter a valid model identifier beginning with {prefix} (maximum 100 characters, no spaces).')
            else:
                try:
                    change(db, 'INSERT INTO AI_Models (provider_name, model_name, cost_per_million_tokens) VALUES (%s,%s,%s)',
                           (provider, name, Decimal(f'{cost:.6f}')))
                    notify('Model registered successfully.')
                except Exception as exc:
                    show_error(exc)
    rows = query(db, 'SELECT * FROM AI_Models ORDER BY model_id')
    st.subheader('Registered models')
    if not rows:
        st.info('No registered models.')
        return
    st.dataframe(pd.DataFrame(rows), hide_index=True)
    by_id = {m['model_id']: m for m in rows}
    mid = st.selectbox('Select a model to manage', list(by_id), format_func=lambda v: f"{v}: {by_id[v]['model_name']}", key=f'edit_model_{mode}')
    m = by_id[mid]
    with st.form(f'price_{mode}_{mid}'):
        price = st.number_input('New estimated price per million tokens ($)', min_value=0.0, max_value=999999.999999, value=float(m['cost_per_million_tokens']), step=0.01, format='%.6f')
        if st.form_submit_button('Update price'):
            try:
                change(db, 'UPDATE AI_Models SET cost_per_million_tokens=%s WHERE model_id=%s', (Decimal(f'{price:.6f}'), mid))
                notify('Model price updated.')
            except Exception as exc:
                show_error(exc)
    st.caption('Changing a price also recalculates historical estimated costs in the SQL view.')
    count = query(db, 'SELECT COUNT(*) AS n FROM Requests WHERE model_id=%s', (mid,))[0]['n']
    if count:
        st.info('A model with request history cannot be deleted. The foreign key protects its records.')
    else:
        confirm = st.checkbox('Confirm removal of this unused model', key=f'remove_model_{mode}_{mid}')
        if st.button('Delete unused model', disabled=not confirm):
            try:
                affected = change(db, 'DELETE FROM AI_Models WHERE model_id=%s AND NOT EXISTS (SELECT 1 FROM Requests WHERE Requests.model_id=AI_Models.model_id)', (mid,))
                notify('Model removed.' if affected else 'Model was not removed; refresh and check its history.')
            except Exception as exc:
                show_error(exc)


def requests_page(db):
    st.subheader('Request history')
    status = st.selectbox('Filter status', ['All', 'Successful', 'Failed'])
    where = {'All': '', 'Successful': 'WHERE p.status_code BETWEEN 200 AND 299',
             'Failed': 'WHERE p.status_code NOT BETWEEN 200 AND 299'}[status]
    rows = query(db, f'''SELECT r.request_id, m.model_name, r.time_stamp, r.prompt_word_count,
        p.tokens_used, p.latency_ms, p.status_code FROM Requests r
        JOIN AI_Models m ON r.model_id=m.model_id
        JOIN Performance_Metrics p ON r.request_id=p.request_id
        {where} ORDER BY r.request_id DESC''')
    if not rows:
        st.info('No matching requests.')
        return
    frame = pd.DataFrame(rows)
    st.dataframe(frame, hide_index=True)
    st.download_button('Download request history CSV', frame.to_csv(index=False), 'requests.csv', 'text/csv')
    st.caption('To create new measured records, send a prompt from AI Gateway using automatic or manual model selection.')
    by_id = {r['request_id']: r for r in rows}
    ids = st.multiselect('Select requests to delete', list(by_id),
                         format_func=lambda v: f"#{v} — {by_id[v]['model_name']} ({by_id[v]['status_code']})", key=f'delete_ids_{mode}_{status}')
    confirm = st.checkbox('I understand deletion also removes associated metrics and changes historical statistics.', key=f'confirm_{mode}_{status}_{ids}')
    if st.button('Delete selected requests', disabled=not ids or not confirm):
        try:
            placeholders = ','.join(['%s'] * len(ids))
            affected = change(db, f'DELETE FROM Requests WHERE request_id IN ({placeholders})', tuple(ids))
            st.session_state.pop(f'last_run_{mode}', None)
            notify(f'{affected} request(s) deleted, including associated metrics.')
        except Exception as exc:
            show_error(exc)


st.set_page_config(page_title='Multi-LLM Gateway', layout='wide')
load_config()
st.title('Multi-LLM API Gateway')
st.caption('Database-driven routing · Python / MySQL / LiteLLM')
mode = st.sidebar.radio('Database', ['Simulation', 'Live API'])
demo = mode == 'Simulation'
page = st.sidebar.radio('Page', ['AI Gateway', 'Manage models', 'Manage requests'])
if demo:
    st.info('Simulation: synthetic results only. No API calls or charges.')
else:
    st.warning('Live API: prompts may incur charges. Changes affect the live database.')
try:
    db = connect(demo)
except Exception as exc:
    st.error(f'MySQL connection failed: {type(exc).__name__}. Check .env and schema setup.')
    st.stop()
try:
    notice = st.session_state.pop('gateway_notice', None)
    if notice and notice[0] == mode:
        st.success(notice[1])
    if st.sidebar.button('Initialize model catalog'):
        try:
            seed(db)
            st.success('Models initialized from models.json.')
        except Exception as exc:
            show_error(exc)
    if page == 'AI Gateway':
        gateway_page(db)
    elif page == 'Manage models':
        models_page(db)
    else:
        requests_page(db)
except Exception as exc:
    show_error(exc)
finally:
    db.close()
