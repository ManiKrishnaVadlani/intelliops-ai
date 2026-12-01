# Deployment preparation

## Local Docker

Run the initialization script once to create a local environment file and start PostgreSQL and Redis. Run `docker compose up --build -d --wait` for API and worker. Docker publishes ports to loopback. The application uses a shared local volume for model artifacts. Start Vite separately.

## Managed deployment

- Create or select an authorized Supabase PostgreSQL database with the vector extension enabled. Supply its TLS connection string as `DATABASE_URL`. Confirm that the migration role can create the application tables, generated columns, and indexes. Run Alembic head against a staging database first.
- Deploy the Railway backend from the repository root with the root Dockerfile. Select `infrastructure/railway.toml` as the configuration file if using config-as-code. Provide `DATABASE_URL`, `REDIS_URL`, a generated `JWT_SECRET`, and `CORS_ORIGINS` with the exact frontend origin. The image reads Railway's `PORT`.
- Run a second Railway service with `python -m backend.worker`. Configure the same `MODEL_S3_BUCKET` on both services to use shared object storage. Set `MODEL_S3_ENDPOINT_URL` for an S3-compatible provider and supply its AWS-compatible credential environment variables. Restrict the worker to uploads and the API to reads in the private artifact bucket. The local Docker alternative uses the shared named volume.
- Deploy `frontend/` with the Vite preset on Vercel. Set `VITE_API_URL` to the HTTPS API origin. The rewrite handles client-side routes. Build and test a preview before promoting it.
- Use an authorized managed Redis endpoint with TLS when offered. API and worker require the same queue namespace and endpoint.
- Configure provider credentials as secret environment variables only if sending workspace evidence to those providers is authorized. Build with `INSTALL_AI=true` to include CPU PyTorch, Sentence Transformers, SHAP, and the optional graph runtime. The default core image remains smaller.

Check API health, registration, tenant isolation, uploads, worker inference, and the frontend deep links on real deployment endpoints. Public deployment has not been performed.

## Versioned workflow configuration

Deploy the API before the worker so its startup migration can create the new tables through revision 0005. Give both services the same PostgreSQL and Redis endpoints. The worker requires PostgreSQL to publish durable model versions. Use a common artifact bucket and avoid exposing Redis or artifact credentials to Vercel. Frontend configuration needs only the public HTTPS API origin through `VITE_API_URL`.

For Copilot, supply the fast and strong model settings to the API only. Use a model that implements OpenAI-compatible function calls for directed tools. Set `INSTALL_AI=true` on the API and worker builds if CPU LSTM, MiniLM or the directed agent are required. The default core image provides the lower-resource synthetic demo, conventional training, and deterministic evidence selection.

Before publishing, verify HTTPS health, browser CORS, worker training and promotion on a staging dataset, and the document index with the intended provider. Set per-provider spend limits in the hosting account before exposing a provider-backed service externally.

### Groq on Railway

Set `GROQ_API_KEY` in the Railway API service's secret variables. Optional `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL` overrides default to `openai/gpt-oss-20b` and `openai/gpt-oss-120b`. Provider settings stay on the API service. Keep the existing `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET` and `CORS_ORIGINS` settings. Build the API with `INSTALL_AI=true` for LangGraph and MiniLM. The worker and Vercel frontend require no Groq key. Confirm workspace data may be sent to the provider before enabling this on a public service.
