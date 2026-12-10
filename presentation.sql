-- Run selected queries in SQLTools. Change this line for simulated data.
USE llm_gateway;

-- 1. Complete attempt history: relationships across all three tables.
SELECT r.request_id, m.provider_name, m.model_name, r.time_stamp,
       r.prompt_word_count, p.tokens_used, p.latency_ms, p.status_code
FROM Requests r JOIN AI_Models m ON r.model_id=m.model_id
JOIN Performance_Metrics p ON r.request_id=p.request_id
ORDER BY r.request_id DESC;

-- 2. Fastest observed model (successful attempts only).
SELECT model_name, ROUND(avg_latency_ms,2) AS average_latency_ms
FROM Model_Performance WHERE avg_latency_ms IS NOT NULL
ORDER BY avg_latency_ms;

-- 3. Mean estimated cost per successful attempt (blended configured rate).
SELECT m.model_name, ROUND(AVG(p.tokens_used*m.cost_per_million_tokens/1000000),8) AS average_cost
FROM AI_Models m JOIN Requests r ON m.model_id=r.model_id
JOIN Performance_Metrics p ON r.request_id=p.request_id
WHERE p.status_code BETWEEN 200 AND 299
GROUP BY m.model_id,m.model_name ORDER BY average_cost;

-- 4. Reliability and sample size.
SELECT model_name, attempts, ROUND(success_rate*100,2) AS success_percentage
FROM Model_Performance WHERE attempts>0 ORDER BY success_percentage DESC;

-- 5. Failed attempts.
SELECT r.request_id,m.model_name,p.status_code,r.time_stamp
FROM Requests r JOIN AI_Models m ON r.model_id=m.model_id
JOIN Performance_Metrics p ON r.request_id=p.request_id
WHERE p.status_code NOT BETWEEN 200 AND 299 ORDER BY r.request_id DESC;

-- 6. Daily usage.
SELECT DATE(r.time_stamp) AS request_date, COUNT(*) AS total_attempts,
       SUM(p.tokens_used) AS total_tokens, ROUND(AVG(p.latency_ms),2) AS mean_attempt_latency_ms
FROM Requests r JOIN Performance_Metrics p ON r.request_id=p.request_id
GROUP BY DATE(r.time_stamp) ORDER BY request_date DESC;

-- 7. The agent's input view.
SELECT * FROM Model_Performance;
