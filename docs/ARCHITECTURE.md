# Architecture

The React application uses Router for workspace navigation, TanStack Query for loading and polling, and Recharts for demand and sales. Vite proxies `/api` locally. A deployed frontend uses `VITE_API_URL`.

FastAPI serves versioned JSON endpoints and CSV exports. The legacy `app.engine` module remains the common source for baseline forecasts, anomaly scores, inventory, and what-if logic. The API uses Pandas for CSV/XLSX decoding and descriptive profiles, then applies the existing row contract. OpenAPI is available at `/docs` and `/openapi.json`.

## Persistence and security

Alembic owns the PostgreSQL schema. Workspaces own accounts, dataset snapshots, document chunks, simulated reorder proposals, and gateway traces. Account lookup derives the workspace from the authenticated user. Parameterized SQL scopes private reads and updates by workspace ID. A composite document foreign key binds a chunk to its workspace. Approvals require the owner role and update only a pending proposal.

Argon2id protects passwords. JWTs use HS256, expire after one hour, and are kept in frontend memory. Redis enforces authentication and copilot limits. The API restricts browser origins and validates supported upload types and sizes. Reorder approval changes a simulated record. For managed hosting, use TLS and a private Redis instance.

## Forecasting

Baseline methods use separate chronological validation, interval calibration, and held-out windows. ML Studio uses three seven-day expanding-window splits to tune linear regression, random forest, and XGBoost. Every fold forecasts recursively from values available at the fold origin. The latest seven days form the held-out comparison across classical and baseline models. The best classical candidate by cross-validation MAE is refit on all observations and written atomically as a Joblib artifact. The ML status endpoint returns evaluation, job status, and future points. Redis retains results for one day. The local worker and API share an artifact volume.

The CPU LSTM benchmark uses a 28-day input window, training-only normalization, validation-based early stopping, a weights-only checkpoint, and recursive held-out inference. It compares against the same final seven days used by the classical benchmark. K-Means and Isolation Forest operate on standardized product-store summary features.

## Knowledge and gateway

Text, Markdown, PDF, and DOCX parsers generate overlapping chunks. MiniLM encodes 384-dimensional normalized vectors. PostgreSQL combines cosine similarity with English full-text search through reciprocal rank fusion. Copilot builds evidence from the selected series and retrieves workspace documents when present. The prompt treats excerpts as untrusted inputs. Answers remain advisory and the provider has no access to approval endpoints.

The gateway supports explicit fast and strong policies and a rule-based automatic route. The automatic route can fall back across configured tiers. Transient failures retry once per provider. A workspace-scoped Redis cache reduces duplicate successful calls. Trace records store model, status, latency, provider usage, estimated cost, and cache state. The trace table omits prompts and responses. Provider quotes determine cost availability.

The directed workflow and durable model schema are described in [agent and model workflows](WORKFLOWS.md). Their migration revisions add conversations, turns, model versions, gateway provider and failure metadata, and an algorithm field.
