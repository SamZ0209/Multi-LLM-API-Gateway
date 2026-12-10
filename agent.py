import argparse
import json
import os
import random
import time
from pathlib import Path

KEYS = {'OpenAI': 'OPENAI_API_KEY', 'Google': 'GEMINI_API_KEY', 'Anthropic': 'ANTHROPIC_API_KEY'}

def connect(demo=False):
    import mysql.connector
    return mysql.connector.connect(host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', '3306')), user=os.getenv('DB_USER', 'root'),
        password=os.getenv('DB_PASSWORD', ''), database='llm_gateway_demo' if demo else 'llm_gateway')

def seed(db):
    models = json.loads(Path(__file__).with_name('models.json').read_text())
    with db.cursor() as c:
        c.executemany('INSERT IGNORE INTO AI_Models (provider_name,model_name,cost_per_million_tokens) VALUES (%s,%s,%s)',
                      [(m['provider_name'],m['model_name'],m['cost_per_million_tokens']) for m in models])
    db.commit()

def history(db):
    with db.cursor(dictionary=True) as c:
        c.execute(
            'SELECT * FROM Model_Performance ORDER BY model_id'
        )
        models = c.fetchall()

    configured = json.loads(
        Path(__file__).with_name('models.json').read_text()
    )

    active_models = {
        m['model_name'] for m in configured
    }

    return [
        m for m in models
        if m['model_name'] in active_models
    ]

def routing_scores(ranked, goal):
    weights = {'balanced': (0.35,0.35,0.30), 'cheap': (0.70,0.10,0.20),
               'fast': (0.10,0.70,0.20), 'reliable': (0.10,0.10,0.80)}[goal]
    max_cost = max((x[1] for x in ranked), default=0) or 1
    max_latency = max((x[2] for x in ranked), default=0) or 1
    return {m['model_id']: weights[0]*cost/max_cost + weights[1]*latency/max_latency + weights[2]*(1-reliability)
            for m,cost,latency,reliability in ranked}

def rank_models(models, goal, words):
    estimates = []
    for m in models:
        tokens = float(m['avg_tokens'] or (words * 1.5 + 250))
        cost = tokens * float(m['cost_per_million_tokens']) / 1e6
        latency = float(m['avg_latency_ms'] or 1500)
        # Smoothed success rate avoids overconfidence after one request.
        n = int(m['attempts'])
        reliability = (float(m['success_rate'] or 0) * n + 2) / (n + 3)
        estimates.append((m, cost, latency, reliability))
    scores = routing_scores(estimates, goal)
    return sorted(estimates, key=lambda x: scores[x[0]['model_id']])

def load_config():
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name('.env'), override=True)

def eligible_models(db, demo):
    return [m for m in history(db) if demo or os.getenv(KEYS.get(m['provider_name'], 'UNKNOWN_PROVIDER_KEY'))]

def add_model(db, provider, model_name, cost):
    try:
        with db.cursor() as c:
            c.execute(
                """
                INSERT INTO AI_Models
                (provider_name, model_name,
                 cost_per_million_tokens)
                VALUES (%s, %s, %s)
                """,
                (provider, model_name, cost)
            )

        db.commit()

    except Exception:
        db.rollback()
        raise
    
def plan_route(db, prompt, goal, demo, explore=False):
    ranked = rank_models(eligible_models(db, demo), goal, len(prompt.split()))
    if explore:
        ranked.sort(key=lambda x: x[0]['attempts'])
    scores = routing_scores(ranked, goal)
    return ranked, scores

def log_attempt(db, model_id, words, tokens, latency, status):
    try:
        with db.cursor() as c:
            c.execute('INSERT INTO Requests (model_id,prompt_word_count) VALUES (%s,%s)', (model_id,words))
            c.execute('INSERT INTO Performance_Metrics (request_id,tokens_used,latency_ms,status_code) VALUES (%s,%s,%s,%s)',
                      (c.lastrowid,tokens,latency,status))
        db.commit()
    except Exception:
        db.rollback()
        raise

def invoke(model, prompt, demo):
    if demo:
        # Synthetic outcomes, not actual model responses or billing.
        profiles = {'OpenAI': (600,0.90), 'Google': (350,0.80), 'Anthropic': (900,0.98)}
        delay, success = profiles.get(model['provider_name'],(500,0.9))
        time.sleep(delay/1000)
        if random.random() > success:
            return '',0,503
        return '[SIMULATED] ' + prompt, max(1,len(prompt.split())*2+30),200
    from litellm import completion
    response = completion(model=model['model_name'], messages=[{'role':'user','content':prompt}],
                          max_tokens=512, timeout=30, num_retries=0)
    return response.choices[0].message.content, int(response.usage.total_tokens),200

def run_agent(db, prompt, goal, demo, explore=False, emit=print, force_failure=False, model_name=None):
    if force_failure and not demo:
        raise ValueError('Forced failure is available only in demo mode.')
    ranked, scores = plan_route(db, prompt, goal, demo, explore)
    if model_name:
        ranked = [x for x in ranked if x[0]['model_name'] == model_name]
    if not ranked:
        raise RuntimeError('No eligible models. Configure an API key or use --demo.')
    emit(f"Objective: {goal} | Mode: {'SIMULATION' if demo else 'LIVE'}")
    emit('Candidate ranking (lower score is better):')
    for i,(m,cost,latency,reliability) in enumerate(ranked, 1):
        emit(f"{i}. {m['model_name']} | score {scores[m['model_id']]:.4f} | cost ${cost:.6f} | latency {latency:.0f} ms | reliability {reliability:.1%} | attempts {m['attempts']}")
    reason = 'Explicit benchmark model' if model_name else 'Fewest historical attempts, then score' if explore else 'Lowest weighted routing score'
    emit(f"Initial selection: {ranked[0][0]['model_name']} ({reason})")
    for index,(m,cost,latency,reliability) in enumerate(ranked):
        emit(f"Trying {m['model_name']}")
        start = time.perf_counter()
        try:
            if force_failure:
                # Deterministic presentation scenario, never sent to a provider.
                answer,tokens,status = ('',0,503) if index == 0 else ('[SIMULATED FALLBACK] '+prompt,40,200)
                time.sleep(0.1)
            else:
                answer,tokens,status = invoke(m,prompt,demo)
        except Exception as e:
            answer,tokens,status = '',0,getattr(e,'status_code',None) or 500
            if not isinstance(status,int): status=500
            emit(f'Provider error: {type(e).__name__}')
        elapsed = round((time.perf_counter()-start)*1000)
        log_attempt(db,m['model_id'],len(prompt.split()),tokens,elapsed,status)
        emit(f'Logged HTTP/status {status}, {tokens} tokens, {elapsed} ms')
        if 200 <= status < 300:
            emit(answer)
            return True
        emit('Trying next available model.')
    emit('All eligible models failed.')
    return False

def main():
    load_config()
    p=argparse.ArgumentParser()
    p.add_argument('prompt',nargs='?')
    p.add_argument('--goal',choices=['balanced','cheap','fast','reliable'],default='balanced')
    p.add_argument('--demo',action='store_true')
    p.add_argument('--explore',action='store_true')
    p.add_argument('--report',action='store_true')
    p.add_argument('--init',action='store_true')
    p.add_argument('--force-failure',action='store_true',help='Demo only: first attempt fails, next succeeds')
    p.add_argument('--model',help='Explicit model for a controlled benchmark; disables fallback')
    a=p.parse_args()
    if not (a.prompt or a.report or a.init): p.error('Provide a prompt, --init or --report')
    if a.force_failure and not a.demo: p.error('--force-failure requires --demo')
    if a.force_failure and a.model: p.error('--force-failure requires multiple candidates')
    db=connect(a.demo)
    try:
        if a.init: seed(db); print('Models initialized.')
        if a.prompt: run_agent(db,a.prompt,a.goal,a.demo,a.explore,force_failure=a.force_failure,model_name=a.model)
        if a.report:
            for m in history(db): print(json.dumps(m,default=str))
    finally: db.close()

if __name__=='__main__': main()
