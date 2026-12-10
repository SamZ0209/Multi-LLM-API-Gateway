# Multi-LLM API Gateway and Request Log System

**Author:** Samuel Zhao  
**Project:** Database Systems

## Overview

This project is a Python and MySQL application that routes user prompts to OpenAI, Google Gemini, or Anthropic Claude. It uses historical cost, latency, and reliability to select a model according to the user's routing objective. Each provider attempt is recorded in MySQL, allowing future routing decisions to use updated performance statistics.

The Streamlit dashboard supports automatic routing, manual model selection, performance charts, model registration, price updates, request management, and CSV exports. The routing agent is rule-based rather than a trained machine learning model.

## Installation

Requirements: Python 3.11 or newer (recommended), MySQL Server 8 or newer, and a terminal for initial setup. SQLTools or MySQL Workbench is optional.

1. Install and start MySQL Server. From the project directory, initialize both databases using a MySQL account with sufficient privileges:

   ```bash
   mysql -u root -p < schema.sql
   mysql -u root -p < schema_demo.sql
   ```

   The SQL files can also be executed in SQLTools or MySQL Workbench.

2. Create a Python virtual environment and install the dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1` instead.

3. Copy `.env.example` to `.env` (or create `.env` manually) and enter your credentials:

   ```env
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=your_mysql_user
   DB_PASSWORD=your_mysql_password
   OPENAI_API_KEY=
   GEMINI_API_KEY=
   ANTHROPIC_API_KEY=
   ```

   The database account needs permission to read and modify records in both databases. API keys are optional for Simulation mode. Live API mode requires at least one configured provider key and an accessible model. Never share or submit the actual `.env` file.

4. Launch the dashboard:

   ```bash
   python -m streamlit run dashboard.py
   ```

   Open `http://localhost:8501` in a browser. MySQL must remain running, but SQLTools does not need to be connected.

5. Select Simulation or Live API in the sidebar. For a fresh database, click **Initialize model catalog** to insert the models from `models.json`, or register models under **Manage models**. Initialization does not overwrite existing prices. Repeat for the other database if needed.

   Review `models.json` before initialization to ensure its model identifiers match the models available in your provider accounts. An old Gemini identifier may need to be replaced. The configured prices are illustrative blended rates, not verified current provider prices.

## Using the Dashboard

### AI Gateway

- Enter a prompt and select Automatic routing or a specific registered model.
- For automatic routing, select Balanced, Cheap, Fast, or Reliable. The routing preview displays scores, estimated costs, latency, reliability, and attempt counts.
- Click **Send request**. The selected model is invoked, and the execution results are recorded automatically. If it fails during automatic routing, the next available model is attempted.
- Manual selection sends the prompt only to the selected model and does not fall back to other models.
- **Explore under-tested models** prioritizes models with fewer recorded attempts.
- Performance tables, bar charts, execution traces, and aggregate statistics are displayed in the dashboard. Performance statistics are queried again after execution; the routing preview is recalculated on the next rerun.

### Manage models

Register a model with its provider, exact LiteLLM model identifier, and estimated price per million tokens. Supported providers are OpenAI (`openai/`), Google (`gemini/`), and Anthropic (`anthropic/`). Update existing prices or delete unused models. A model with request history cannot be deleted until its referencing requests are removed. Registration does not verify API availability.

The dashboard uses the MySQL catalog for routing; `models.json` is used for initialization. The terminal agent may use a separate JSON-based eligibility filter.

### Manage requests

View request history, filter successful or failed attempts, download records as CSV, and delete selected requests after confirmation. Deleting a request also deletes its associated performance metrics and changes historical statistics. New performance records are created by sending prompts through AI Gateway, not by manually entering fabricated metrics.

## Database Design

The live database is `llm_gateway`. The separate simulation database is `llm_gateway_demo`. Both use the same three-table structure.

| Table | Description |
| --- | --- |
| `AI_Models` | Model ID, provider, model name, and configured price per million tokens. |
| `Requests` | Request ID, model foreign key, timestamp, and prompt word count. |
| `Performance_Metrics` | Metric ID, unique request foreign key, tokens used, latency in milliseconds, and status code. |

`AI_Models` has a one-to-many relationship with `Requests`. A request has at most one performance record, enforced by a unique foreign key. The application inserts the request and metrics together in one transaction. `ON DELETE CASCADE` removes associated metrics when a request is deleted.

`Model_Performance` is a SQL view that uses `LEFT JOIN`, `GROUP BY`, `COUNT`, `AVG`, `CASE`, and `SUM` to calculate historical statistics. Models without request history remain visible. Only successful attempts contribute to average latency and average token consumption. Attempts and success rates include recorded failures.

Each request row represents one provider attempt; a prompt that triggers fallback can produce multiple rows. Prompt text and AI responses are not stored in MySQL.

## Routing Algorithm

The agent calculates a weighted score for each eligible model:

`Score = wc × C + wl × L + wr × (1 - R)`

- Estimated cost = average tokens × configured price per million / 1,000,000.
- C = estimated cost divided by the highest candidate cost.
- L = estimated latency divided by the highest candidate latency.
- R = (successful attempts + 2) / (total attempts + 3).

| Objective | Cost | Latency | Reliability |
| --- | ---: | ---: | ---: |
| Balanced | 35% | 35% | 30% |
| Cheap | 70% | 10% | 20% |
| Fast | 10% | 70% | 20% |
| Reliable | 10% | 10% | 80% |

Weights are manually defined. A lower score is preferred. For models without successful history, the agent uses a default latency of 1,500 ms and a token estimate of `prompt words × 1.5 + 250`. New attempts update the historical estimates, not the weights.

## Simulation Mode

Simulation uses synthetic responses, latency, token counts, and failures without calling external APIs or incurring API charges. The forced fallback option demonstrates how the system handles a failed provider attempt. Simulation records are stored separately and never influence live routing. Live mode does not automatically switch to simulation when providers fail.

## Project Files

| File | Purpose |
| --- | --- |
| `agent.py` | Database connection, model scoring, API invocation, and transactional logging. |
| `dashboard.py` | Streamlit interface, execution management, charts, and CRUD operations. |
| `schema.sql` | Live database tables, constraints, and performance view. |
| `schema_demo.sql` | Simulation database schema. |
| `models.json` | Initial model catalog and illustrative prices. |
| `analysis.sql` | Queries for inspecting historical performance and request records. |
| `requirements.txt` | Python dependencies. |
| `.env.example` | Credential configuration template. |
| `database_export.sql` (optional) | Export of an existing live database, including request history. |

The current dashboard requires the upgraded `agent.py` containing `load_config()` and `routing_scores()` in addition to `connect()`, `seed()`, `rank_models()`, `invoke()`, and `log_attempt()`.

If an existing database export is supplied, it can be imported instead of initializing a fresh live database using `mysql -u root -p < database_export.sql`. Review the export before importing because it may replace existing tables. Set up the simulation database separately.

## Limitations

- Historical averages are estimates, not guarantees of future performance. Small samples and development errors can distort reliability.
- A successful status indicates API execution, not factual correctness of the AI response.
- Prices use a single blended token rate. Updating a price also changes historical estimated costs; these estimates are not billing invoices.
- Failed requests with unknown token usage are recorded as zero tokens, which may underestimate actual charges.
- Model registration does not guarantee provider access. Live requests require valid credentials and may incur costs, including fallback attempts.
- This is a local, single-user demonstration application. It does not implement authentication or administrator access control and should not be exposed publicly without additional security.
