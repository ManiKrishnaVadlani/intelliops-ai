# IntelliOps AI completion report

## Delivery status

The existing retail project now has a FastAPI and React platform backed by PostgreSQL and Redis. The original `app/`, `web/`, and six legacy tests remain available. The production-readiness scope is partial. The local demo, authenticated retail workflows, asynchronous training, and offline evaluations are the verified deliverables. Live providers and public deployment require authorized configuration.

## Implemented workflows

- A responsive dashboard with sales history, dataset upload and export, descriptive profiles, baseline forecasts, anomaly review, inventory intelligence, scenario analysis, and simulated reorder approvals.
- Private workspaces with Argon2id passwords, short-lived JWTs, workspace-scoped SQL, owner-only decisions, restricted browser origins, upload validation, and Redis rate limits.
- RQ training and inference using linear regression, random forest, and XGBoost. The benchmark preserves all four original baselines. ML Studio also exposes K-Means product-store segments, Isolation Forest profile flags, and optional SHAP explanations.
- A CPU PyTorch LSTM benchmark with backpropagation, early stopping, checkpoint reload, and held-out inference.
- PDF, DOCX, Markdown, and text ingestion, overlapping chunks, Sentence Transformers embeddings, PostgreSQL cosine and lexical retrieval, and numbered source excerpts.
- An optional bounded LangGraph evidence workflow and a local MCP stdio server for read-only demo tools. The standard copilot and agent use computed retail evidence with a configurable OpenAI-compatible gateway.
- Three gateway policies, retries, automatic fallback, a workspace-scoped Redis cache, usage and cost estimates, and persisted trace metadata. The React workspace exposes those traces.
- Local Docker, Alembic migrations, Railway and Vercel configuration, and a managed PostgreSQL and Redis setup guide. The artifact adapter supports a shared local volume or an S3-compatible bucket.

## Dataset and forecast benchmark

The dataset is synthetic, generated from seed 120, with 2,352 daily observations across 196 days, six products, and two stores. Each product-store series has a complete calendar. The benchmark below uses Trail Bottle at Central and holds out the final seven days. Classical model selection uses three expanding-window validation folds. The LSTM uses a separate early-stopping validation window.

| Model | Expanding-window MAE | Held-out MAE | Held-out RMSE | Held-out WAPE |
| --- | ---: | ---: | ---: | ---: |
| Last observation | 5.571 | 2.571 | 3.625 | 8.29% |
| Weekly seasonal | 3.571 | 3.286 | 4.259 | 10.60% |
| Seasonal rolling | 2.819 | 2.291 | 2.637 | 7.39% |
| Ridge autoregression | 2.735 | 2.754 | 3.410 | 8.88% |
| Linear regression | 3.258 | 1.865 | 2.618 | 6.02% |
| Random forest | 2.843 | 2.534 | 2.968 | 8.17% |
| XGBoost | 3.011 | 2.462 | 3.111 | 7.94% |
| CPU LSTM | — | 3.718 | 3.976 | 11.99% |

Random forest was selected by cross-validation among the fitted classical candidates. Linear regression had the lowest held-out MAE on this particular series. The LSTM trained for 12 epochs and had an early-stopping validation MAE of 3.192. These are single-series synthetic results. See [forecast_results.json](evaluation/forecast_results.json).

## Agent and gateway evaluation

The contract benchmark runs five intent families across 12 series and compares 60 cases under each of the three policies. All 60 cases met the evidence, route, and mocked response contracts for each policy. There were 960 fixture tokens per policy. Total mocked gateway time was 23.38 ms for always-cheap, 17.27 ms for always-strong, and 16.80 ms for automatic routing in the saved run. These timings exclude network and real model inference. The benchmark uses an HTTP mock and fixture document excerpts. Separate tests cover retry, fallback, and caching. No live generation quality, provider latency, token usage, cost, or citation-accuracy result was measured. See [agent_contract_results.json](evaluation/agent_contract_results.json).

## Verification of the original platform baseline

- Six original regression tests passed on Python 3.13.3.
- Alembic revision 0003 was verified against the running PostgreSQL instance. The final integration run passed 12 tests against PostgreSQL and Redis with real CPU MiniLM embeddings. It covered registration and login, private dataset and document isolation, pgvector retrieval, gateway retry and fallback, S3 adapter serialization with a test double, and SHAP additivity. The Windows Hugging Face cache required a physically shorter path under the temporary directory.
- The Linux API and worker images built. PostgreSQL, Redis, the API, and the worker passed Compose startup on the local machine.
- The worker accepted a real queued job, trained and persisted its estimator, and returned seven inference points from the saved artifact.
- Chromium exposed a query validation defect on nondefault forecast horizons. The API now parses the horizon as an integer before restricting allowed values. The rerun passed the dashboard, 14-day forecast, and inventory path.
- The MCP stdio handshake, tool listing, and synthetic sales invocation passed.
- TypeScript and the Vite production build passed. Vite reported a bundle-size warning. Ruff and Python package consistency checks passed.
- Security checks covered authentication, dataset and document isolation, and cross-origin settings. A production security audit remains open.

## Runtime and dependency versions

| Layer | Versions |
| --- | --- |
| Host | Windows, Python 3.13.3, Node 22.18.0, npm 10.9.3, Git 2.55.0 |
| Containers | Docker 29.9.3, Compose 5.7.0, PostgreSQL 17.12, pgvector 0.8.7, Redis 7 Alpine image |
| API and persistence | FastAPI 0.165.0, Pydantic 2.14.4, Uvicorn 0.55.0, SQLAlchemy 2.1.9, Alembic 1.20.1, Psycopg 3.3.9, Redis client 8.2.0, RQ 3.0.1, HTTPX 0.29.0, Boto3 1.44.16 |
| Data and models | Pandas 3.1.2, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1, XGBoost 3.4.1, Joblib 1.6.0, CPU PyTorch 2.15.0, SHAP 0.54.1 |
| NLP and agents | Sentence Transformers 6.3.0, Transformers 5.24.1, LangGraph 1.2.24, LangChain Core 1.8.5, MCP SDK 2.3.0 |
| Frontend and tests | React 19.2.0, Vite 7.2.2, TypeScript 5.9.3, Tailwind 4.1.17, React Router 7.9.6, TanStack Query 5.90.8, Recharts 3.5.0, pytest 9.2.0, Playwright 1.57.0 |

The Docker build uses the CPU-only XGBoost distribution on Linux. The initial Windows PyTorch install exceeded the long checkout path limit. A temporary drive alias allowed installation of the CPU wheel into the requested project virtual environment. Scoped PowerShell script invocations used a process-only flag. No global policy setting changed.

## Startup and endpoints

On this machine port 8000 was occupied, so the verified Docker API binds to port 8010. Run from the repository root. The initialization script creates a git-ignored local environment file if needed.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/Initialize-Local.ps1
$env:INTELLIOPS_API_PORT = '8010'
docker compose up --build -d --wait
npm.cmd --prefix frontend ci
$env:INTELLIOPS_PROXY_URL = 'http://127.0.0.1:8010'
npm.cmd --prefix frontend run dev
```

- [Dashboard](http://127.0.0.1:5173) was left running with Vite. The proxy returned the expected 2,352 demo observations.
- [FastAPI docs](http://127.0.0.1:8010/docs)
- [API health](http://127.0.0.1:8010/api/v1/health)

Native setup and optional AI installation are documented in the [README](README.md). No public URLs were deployed or verified.

## File changes

- Added `backend/` with API, auth, SQL session management, three Alembic migrations, processing and training, artifact handling, the worker, retrieval, routing, traces, LangGraph, and MCP.
- Added `frontend/` with the React application, styles, package lock, Vite and Vercel settings, and Playwright configuration and test.
- Added `data/README.md`, `notebooks/retail_exploration.ipynb`, `model_artifacts/README.md`, and `evaluation/` benchmark scripts and measured outputs.
- Added `scripts/` for bootstrap, startup, verification, and worker and MCP smoke checks. Added `tests/test_platform.py`.
- Added `Dockerfile`, `compose.yaml`, `alembic.ini`, dependency files, environment template, Railway configuration, and the platform CI workflow.
- Updated `README.md`, `.gitignore`, the legacy CI test selector, and architecture documentation. Added deployment, career, and 100-question interview documentation.

## Remaining work and limitations

- Live LLM benchmark, live provider health probes, and public deployment require authorized provider credentials and hosting accounts. S3 was exercised with a test double. An actual bucket needs credentials and a staging smoke test.
- MCP remains limited to the read-only synthetic demo. Provider-directed tools require a compatible endpoint and credentials.
- The registry captures offline held-out metrics and a descriptive distribution statistic. Continuous production prediction monitoring, automated retraining, and a persistent promotion audit trail remain open.
- MLflow, DVC, Evidently, Langfuse, and RAGAS integrations remain open. PostgreSQL provides local tracing, the model registry, and durable scores. The deterministic RAG scorer covers labeled retrieval and citation judgments.
- The provided dataset has no verified classification labels. Supervised classification and an M5 or other licensed dataset adapter remain open.
- The UI consolidates workflows into the dashboard. shadcn/ui, a standalone landing page, report builder, separate playground, and evaluation dashboard remain open.
- Production hardening still requires infrastructure-specific TLS, deployment access policies, security review, and end-to-end managed-service verification.
- The supplied workspace had no Git metadata visible to Codex. Files were edited in place and no commit was created.

## Deployment-readiness update

### Implemented

- Added provider-directed structured function calls in LangGraph. The graph supports read-only sales, forecasts, inventory, anomalies, scenarios, and workspace retrieval. Arguments are validated and each run has a tool and time budget. User and workspace-scoped PostgreSQL conversations retain answers, citations, and tool traces. The deterministic evidence workflow and public synthetic demo remain available.
- Added a PostgreSQL registry and a worker that persists completion and failure. Completed versions retain the series, algorithm, dataset hash, scores, training parameters and artifact location. Owners can promote a version or restore a previous version by promoting it again. The API serves the active version through the promoted-model endpoint.
- Added CPU LSTM training and checkpoint inference to the same versioning workflow as classical models. The registry view compares held-out scores and shows a descriptive two-sample KS statistic for the most recent 28 days.
- Added provider tier and failure code to local PostgreSQL traces. Directed-run token and cost fields describe the final provider response. Added an offline scorer for labeled retrieval recall, reciprocal rank and citation precision.
- Added saved conversation, trace and registry views, accessible request announcements, and an asynchronously loaded chart bundle. Updated React Router to 7.18.7. Added Vitest 3.2.6, React Testing Library 16.3.0 and jsdom 26.1.0. Core backend versions and the original measured forecast benchmark are unchanged.

### Verified in this update

- **15 Python tests passed** with PostgreSQL, Redis and real MiniLM embeddings, including the six original regressions. Additional tests cover provider-selected and unknown tool execution with a mocked response, private conversation access, labeled RAG metric computation, and real CPU LSTM training, checkpoint loading and inference. Real retrieval is distinct from mocked generation.
- The core Docker API and worker built and started on loopback. The worker smoke test trained a classical model, served it from the durable registry, promoted it, returned the active forecast, and denied reads and promotion from a different workspace.
- PostgreSQL reported Alembic revision **0005**. The API health endpoint passed. A preflight check confirmed the configured local origin and rejected an unrelated origin.
- **Two Vitest tests and one Chromium end-to-end test passed** after the React Router upgrade. TypeScript and the production Vite build passed. The main JavaScript chunk was 283.82 kB and the lazy chart chunk was 331.14 kB. Both were below the 500 kB warning threshold.
- Python dependency consistency and Ruff passed. The final production npm audit reported **zero known vulnerabilities** after the Router update. This was a production npm dependency scan. Broader Python dependency and production security audits remain open.
- The existing benchmark measured 1.865 units of MAE for linear regression and 3.718 units for CPU LSTM on one synthetic series. The existing 60-case-per-policy gateway benchmark uses mocked responses. No live model quality, costs, or answer faithfulness were measured in this update.

### Files changed

- Backend entry points, gateway, trace persistence, directed agent, conversation storage, model registry, and migrations `0004` and `0005`.
- Frontend conversation and registry views, chart and request-state components, frontend tests, package files, and CI steps.
- Docker Compose, worker smoke script, backend tests, RAG metric scorer, ignore rules, README, architecture, deployment and interview documentation.

### Deployment gate

Local source and artifacts are prepared for review. Managed-host verification and public deployment need authorized account access. Provision or select a pgvector-enabled PostgreSQL instance, managed Redis and a private artifact bucket. Configure the Railway API and worker with shared database, queue and storage settings. Deploy the API before the worker. Deploy the Vercel frontend with `VITE_API_URL` set to the API HTTPS origin and set the API's `CORS_ORIGINS` to the exact Vercel origin. Configure provider credentials on the API only if live Copilot is required. The complete setup and staging checks are in [deployment](docs/DEPLOYMENT.md).

Live provider evaluation, continuous accuracy monitoring, MLflow, DVC, external Langfuse, and RAGAS remain open. The lightweight Docker build serves the deterministic demo and classical worker. The CPU LSTM was verified in the native Python runtime. The optional AI Docker image and managed artifact storage need stage verification.

Current local endpoints are the [Vite dashboard](http://127.0.0.1:5173) when Vite is running and [FastAPI docs](http://127.0.0.1:8010/docs). No Git checkout metadata was present. Repository creation and public publication remain user-controlled.

## Live Groq verification

The authenticated Groq model catalog listed `openai/gpt-oss-20b` and `openai/gpt-oss-120b`. Both produced structured tool calls. The gateway now selects these as the fast and strong defaults at `https://api.groq.com/openai/v1`. It reads the key from the API environment. A fully configured custom tier overrides the Groq defaults. The public synthetic demo still runs without a provider. [Groq model catalog and pricing](https://console.groq.com/docs/models)

### Measured evaluation

The local API registered an isolated test workspace and indexed one synthetic policy through MiniLM and pgvector. Only the synthetic retail data and synthetic policy were sent to Groq. All seven API cases returned HTTP 200 and their conversations were readable afterward.

| Case | Expected result verified | API wall time |
| --- | --- | ---: |
| Cheap sales | Sales tool returned 50,446 units | 3,455 ms |
| Strong forecast and inventory | First-day demand 26, stock 178, recommended reorder 242 | 2,019 ms |
| Auto anomaly and scenario | Zero anomalies, adjusted lead time 8 days, reorder 354 | 2,018 ms |
| Policy | Retrieval supported the 48-hour manager approval deadline and source 1 | 1,594 ms |
| Missing policy fact | No overnight order cutoff was given | 1,451 ms |
| Cache fill | Stock 178 | 738 ms |
| Cache repeat | Matching result, cache hit, zero provider requests | 258 ms |

All seven requested tool executions appeared in saved traces across five directed cases. The forecast answer also produced citation-style markers for computed results with no document sources. Its numbers matched the tools. The directed prompt now explicitly reserves citations for retrieved documents and directs the model to acknowledge missing facts. The live run covered observable answers and tools, with no claim of a general citation accuracy rate. Model-performance comparison has no dedicated directed tool.

The instrumented run issued **13 Groq completion requests**, all successful, plus one successful model-list request. The 20B model handled 10 completions with 4,794 input and 578 output tokens. The 120B model handled three with 1,816 input and 201 output tokens. Published rate equivalents total **about USD 0.00177** for the 13 completions. This is a list-price estimate. No quota or provider error appeared in that run. Browser verification was separate from these counts. Backend traces retain the final provider response usage for each directed run. The measurement above counts every provider call.

Chromium verified sign-up, indexing a synthetic policy, and displaying a real Groq answer, citation and tool trace in saved conversation history. Retry, fallback, provider error, timeout and rate-limit behavior were checked with controlled test responses. The existing Vitest tests cover loading and error announcements. Core Docker services started and the production frontend built successfully. The native optional-AI runtime was used for the live directed and RAG checks.

No Railway deployment was performed. Railway needs `GROQ_API_KEY` as an API service secret, with `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL` optional, plus the existing database, queue and CORS configuration. An AI-enabled API build is required for directed tools and embeddings. The secret stays outside the repository and frontend build.

## Final cloud preparation verification

- The corrected live Groq forecast returned 26 first-day units, 178 on hand and a 242-unit reorder, with no document citation markers. The synthetic manager-approval answer cited excerpt [1] for the 48-hour deadline. The missing cutoff question acknowledged unavailable evidence and made no citation claim. All three requests returned HTTP 200. The retest used seven successful provider completions, with 3,985 prompt and 289 completion tokens. End-to-end times were 9.57 s for forecast and inventory, 3.38 s for the policy and 3.70 s for the missing fact.
- Both `INSTALL_AI=true` Docker services built and started locally. The API image reported 2,487,811,428 bytes. CPU PyTorch 2.15.0+cpu generated a 384-dimensional MiniLM vector inside the image. The first embedding took 24.45 seconds including the public model download and reached 586 MiB peak process RSS. Tests used no GPU. The build keeps package caches out of the image and bounds CPU math threads. The lean worker build is appropriate when classical training is sufficient.
- Alembic revision 0005, PostgreSQL and Redis readiness, local CORS, queued classical training, promotion, inference, and artifact isolation passed. The worker wrote a Joblib artifact and the API read it over S3 against a disposable local Moto server. Managed-provider credentials and an actual hosted storage round trip remain staging gates.
- All 19 Python tests passed. The prior Platform CI failure occurred at Chromium dependency installation. The workflow now uses the pinned matching Playwright Linux image. Chromium passed locally in that image after a clean npm install.
- Public signup can be disabled after owner bootstrap. Redis-backed deployment-wide Copilot and training quotas complement existing workspace limits. An unauthenticated visitor still has the synthetic dashboard.
- Recommended low-traffic planning range is USD 8–16 per month under the assumptions in the [cloud rollout guide](docs/DEPLOYMENT.md). Cloud provisioning, billing activation and public application deployment remain pending explicit authorization.

## Strict zero-cost portfolio profile

Added a separate lightweight Dockerfile and dependency list, with the existing full local Docker application retained. The free image publishes live deterministic retail workflows and a labeled historical model comparison. It supports closed, optional operator-only synthetic tool calling, while excluding cloud training, uploads, private vector retrieval and model binaries. The default public demo needs no database, Redis or Groq credential.

Local constrained Docker measurement used the official Render Free resource limits of 512 MiB and 0.1 CPU. The image was 356,087,444 bytes. Uvicorn readiness was 34.38 seconds from container start. The public browser workflow passed with 75.94 MiB peak cgroup memory and 61.26 MiB in the Docker statistics sample. All 20 Python tests, two frontend tests and the Vite production build passed for this update.

[Setup, limitations and official provider sources](docs/FREE_DEPLOYMENT.md). Hosted services and public URLs remain pending account authorization.

The optional authenticated free-profile test also passed with local PostgreSQL and Redis and live Groq. Startup including migration was 51.15 seconds. The first directed inventory turn took 18.28 seconds and verified stock 178, reorder 242, the inventory tool and saved history. Peak memory was 117.63 MiB under the same quota.

## Production frontend incident

A fresh Chromium session reproduced the deployment failure. The deployed bundle requested `https://intelliops-ai.onrender.co` for datasets and analytics. The incorrect host returned unrelated content without access-control headers. Chromium reported CORS errors and `net::ERR_FAILED`, which the old client mislabeled as a possible cold start. The correct Render hostname returned JSON with HTTP 200 and allowed the exact frontend origin. Direct preflight requests for GET and for POST with Authorization and Content-Type passed against the correct host.

The public production hostname now resolves to the canonical Render API regardless of a stale Vercel build variable. Local and custom hosts preserve their existing configuration. The client distinguishes browser fetch failure, timeout, invalid JSON, backend errors and retryable hosting failures. Free-mode Datasets displays its supported preview and CSV export without requesting the deliberately disabled profile endpoint.
