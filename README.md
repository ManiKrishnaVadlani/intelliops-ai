# IntelliOps AI

IntelliOps AI is a retail decision workspace for sales analytics, demand forecasting, inventory risk, simulated reorder approval, and document-grounded analysis. The public demo contains 2,352 synthetic observations. Signed-in users can import data and work in private PostgreSQL workspaces.

## Architecture and stack

React and TypeScript provide the dashboard through Vite. FastAPI serves versioned endpoints, PostgreSQL and pgvector store workspace data and document embeddings, Redis and RQ run background training, and model artifacts use a shared volume or private S3-compatible storage. Forecasting uses scikit-learn, XGBoost, and an optional CPU PyTorch LSTM. The optional AI stack uses sentence-transformers MiniLM, LangGraph, and OpenAI-compatible providers. [Architecture](docs/ARCHITECTURE.md) · [Deployment](docs/DEPLOYMENT.md)

## Measured results and limitations

On one synthetic series (Trail Bottle at Central), linear regression reached a seven-day held-out MAE of **1.865 units** and the CPU LSTM reached **3.718 units**. The gateway contract benchmark used mocked responses for 60 cases per routing policy. Provider quality, live costs, and managed hosting remain unverified. The model dashboard shows held-out scores and descriptive distribution shifts. Continuous production accuracy monitoring and integrations with MLflow, DVC, Langfuse, and RAGAS remain open. [Forecast results](evaluation/forecast_results.json) · [Mocked agent results](evaluation/agent_contract_results.json) · [Completion report](PROJECT_COMPLETION_REPORT.md)

## Local startup on Windows

Prerequisites are Python 3.13, Node.js 22.12 or later, npm, and Docker Desktop with Compose.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Initialize-Local.ps1
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-core.txt
npm.cmd --prefix frontend ci
```

Start the API and frontend in separate terminals.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Start-Api.ps1
npm.cmd --prefix frontend run dev
```

Open [the dashboard](http://localhost:5173) or [the OpenAPI console](http://127.0.0.1:8000/docs). The demo opens without an account. Use **Account** to create a private workspace. The execution-policy argument is scoped to each script process.

To run both API and Linux worker in Docker, stop the native API process and run `docker compose up --build -d --wait`. Keep the Vite frontend running. The ML Studio requires the worker and shared artifact volume.

## Optional AI dependencies

The core Docker image serves retail analytics, ML Studio, and the gateway. For document embeddings, install the CPU PyTorch wheel and the sentence-transformer runtime in the native API environment.

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0+cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-embeddings.txt
```

Install the optional bounded agent, MCP server, and SHAP with these commands.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-agent.txt
.\.venv\Scripts\python.exe -m backend.mcp_server
```

A long Windows checkout path can prevent PyTorch from installing its headers. Use a short workspace path or a temporary drive alias for the install. The first embedding call downloads the MiniLM model unless it is already cached. Point `HF_HOME` at a short cache path on Windows if the default path exceeds the filesystem limit. Set `INSTALL_AI=true` before building Compose to enable these AI packages in the API container.

Configure `LLM_FAST_BASE_URL`, `LLM_FAST_API_KEY`, and `LLM_FAST_MODEL` in the API process environment for the fast tier. Use the equivalent `LLM_STRONG_*` variables for the strong tier. Base URLs should include the provider's API version prefix. Optional `LLM_{FAST,STRONG}_{INPUT,OUTPUT}_PER_MILLION` variables enable dollar estimates. The copilot sends the selected forecast, inventory evidence, and matching document excerpts to the configured provider.

## Verify

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Verify-Local.ps1
.\.venv\Scripts\python.exe -m ruff check backend evaluation tests/test_platform.py
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m evaluation.forecast_benchmark --classical-only
```

Omit `--classical-only` once CPU PyTorch is installed. For Chromium testing, set `PLAYWRIGHT_BROWSERS_PATH` to `.worktmp\playwright` as an absolute path, install Chromium with `node frontend/node_modules/@playwright/test/cli.js install chromium`, then run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Test-Browser.ps1` while the API is running. If port 8000 is occupied, set INTELLIOPS_API_PORT to 8010 before starting Compose and INTELLIOPS_PROXY_URL to http://127.0.0.1:8010 before starting Vite or the browser test.

See [architecture](docs/ARCHITECTURE.md), [deployment](docs/DEPLOYMENT.md), [dataset schema](data/README.md), and the [completion report](PROJECT_COMPLETION_REPORT.md). The legacy app remains in `app/server.py` and `web/` as the source of regression coverage.

## Conversations and versioned ML

See [agent and model workflows](docs/WORKFLOWS.md) for provider-directed tool use, private saved conversations, model promotion, CPU LSTM setup, and evaluation. Run `npm.cmd --prefix frontend test` for the frontend unit tests. Set `INSTALL_AI=true` on both API and worker builds for containerized LSTM training and provider-directed tool execution.

## Live Groq Copilot

Put your Groq key in the ignored local `.env` as `GROQ_API_KEY`, then restart the API. The native Windows launcher loads it into the API process, and Compose passes it to the API container. The fast default is `openai/gpt-oss-20b` and the strong default is `openai/gpt-oss-120b`. Optional `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL` settings override those defaults. A fully configured custom `LLM_FAST_*` or `LLM_STRONG_*` tier takes precedence. [Groq model catalog](https://console.groq.com/docs/models)

For directed tools and document indexing, install the optional AI dependencies locally or build the API with `INSTALL_AI=true`. Sign in, select **Copilot**, and choose **Provider-directed tools**. The public dashboard retains its local synthetic demo. Copilot sends selected business evidence and retrieved excerpts to the configured provider.

In Railway, set `GROQ_API_KEY` as a secret on the API service only. Optional service variables are `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL`. The Groq base URL is built in. Use the existing Railway database, Redis and CORS settings and enable the optional AI build for directed tools and embeddings. Vercel requires only the existing public `VITE_API_URL`.

## Zero-cost portfolio option

For a public, noncommercial portfolio on a strict zero budget, use the separate Render Free image and Vercel Hobby settings. The public demo computes forecasts and inventory live and labels its offline model comparison. Private RAG and training remain available in the complete local application. [Zero-cost deployment guide](docs/FREE_DEPLOYMENT.md)
