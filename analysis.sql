USE llm_gateway;
SELECT * FROM Model_Performance;
SELECT model_name, avg_latency_ms FROM Model_Performance WHERE avg_latency_ms IS NOT NULL ORDER BY avg_latency_ms;
SELECT model_name, estimated_cost FROM Model_Performance ORDER BY estimated_cost DESC;
SELECT r.request_id, m.model_name, r.time_stamp, p.status_code, p.tokens_used, p.latency_ms
FROM Requests r JOIN AI_Models m ON r.model_id=m.model_id JOIN Performance_Metrics p ON r.request_id=p.request_id ORDER BY r.request_id DESC;
