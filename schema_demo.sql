CREATE DATABASE IF NOT EXISTS llm_gateway_demo;
USE llm_gateway_demo;
CREATE TABLE IF NOT EXISTS AI_Models (
 model_id INT AUTO_INCREMENT PRIMARY KEY,
 provider_name VARCHAR(50) NOT NULL,
 model_name VARCHAR(100) NOT NULL,
 cost_per_million_tokens DECIMAL(12,6) NOT NULL,
 UNIQUE(provider_name, model_name), CHECK(cost_per_million_tokens >= 0)
);
CREATE TABLE IF NOT EXISTS Requests (
 request_id INT AUTO_INCREMENT PRIMARY KEY,
 model_id INT NOT NULL,
 time_stamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 prompt_word_count INT NOT NULL,
 FOREIGN KEY(model_id) REFERENCES AI_Models(model_id) ON UPDATE CASCADE,
 CHECK(prompt_word_count >= 0)
);
CREATE TABLE IF NOT EXISTS Performance_Metrics (
 metric_id INT AUTO_INCREMENT PRIMARY KEY,
 request_id INT NOT NULL UNIQUE,
 tokens_used INT NOT NULL,
 latency_ms INT NOT NULL,
 status_code INT NOT NULL,
 FOREIGN KEY(request_id) REFERENCES Requests(request_id) ON DELETE CASCADE ON UPDATE CASCADE,
 CHECK(tokens_used >= 0), CHECK(latency_ms >= 0)
);
CREATE OR REPLACE VIEW Model_Performance AS
SELECT m.model_id, m.provider_name, m.model_name, m.cost_per_million_tokens,
 COUNT(p.metric_id) AS attempts,
 AVG(CASE WHEN p.status_code BETWEEN 200 AND 299 THEN 1.0 WHEN p.metric_id IS NOT NULL THEN 0.0 END) AS success_rate,
 AVG(CASE WHEN p.status_code BETWEEN 200 AND 299 THEN p.latency_ms END) AS avg_latency_ms,
 AVG(CASE WHEN p.status_code BETWEEN 200 AND 299 THEN p.tokens_used END) AS avg_tokens,
 SUM(p.tokens_used * m.cost_per_million_tokens / 1000000) AS estimated_cost
FROM AI_Models m LEFT JOIN Requests r ON m.model_id=r.model_id
LEFT JOIN Performance_Metrics p ON r.request_id=p.request_id GROUP BY m.model_id,m.provider_name,m.model_name,m.cost_per_million_tokens;
