# Deployment preparation

For the strict zero-cost portfolio configuration, use [free deployment](FREE_DEPLOYMENT.md). The managed worker and Railway Hobby configurations below are separate paid-capable options.

## Local Docker

Run the initialization script once to create a local environment file and start PostgreSQL and Redis. Run `docker compose up --build -d --wait` for API and worker. Docker publishes ports to loopback. The application uses a shared local volume for model artifacts. Start Vite separately.

## Managed deployment

- Create or select an authorized Supabase PostgreSQL database with the vector extension enabled. Supply its TLS connection string as `DATABASE_URL`. Confirm that the migration role can create the application tables, generated columns, and indexes. Run Alembic head against a staging database first.
- Deploy the Railway backend from the repository root with the root Dockerfile. For a new service, apply the dashboard settings below. Provide `DATABASE_URL`, `REDIS_URL`, a generated `JWT_SECRET`, and `CORS_ORIGINS` with the exact frontend origin. The image reads Railway's `PORT`.
- Run a second Railway service with `python -m backend.worker`. Configure the same `MODEL_S3_BUCKET` on both services to use shared object storage. Set `MODEL_S3_ENDPOINT_URL` for an S3-compatible provider and supply its AWS-compatible credential environment variables. Use service-scoped storage credentials where the provider supports them. The local Docker alternative uses the shared named volume.
- Deploy `frontend/` with the Vite preset on Vercel. Set `VITE_API_URL` to the HTTPS API origin. The rewrite handles client-side routes. Build and test a preview before promoting it.
- Use an authorized managed Redis endpoint with TLS when offered. API and worker require the same queue namespace and endpoint.
- Configure provider credentials as secret environment variables only if sending workspace evidence to those providers is authorized. Build with `INSTALL_AI=true` to include CPU PyTorch, Sentence Transformers, SHAP, and the optional graph runtime. The default core image remains smaller.

Check API health, registration, tenant isolation, uploads, worker inference, and the frontend deep links on real deployment endpoints. Public deployment has not been performed.

## Versioned workflow configuration

Deploy the API before the worker so its startup migration can create the new tables through revision 0005. Give both services the same PostgreSQL and Redis endpoints. The worker requires PostgreSQL to publish durable model versions. Use a common artifact bucket and avoid exposing Redis or artifact credentials to Vercel. Frontend configuration needs only the public HTTPS API origin through `VITE_API_URL`.

For Copilot, supply the fast and strong model settings to the API only. Use a model that implements OpenAI-compatible function calls for directed tools. Build the API with `INSTALL_AI=true` for MiniLM, the directed agent and LSTM inference. Enable the same build option on the worker for LSTM training. The default core image provides the lower-resource synthetic demo, conventional training, and deterministic evidence selection.

Before publishing, verify HTTPS health, browser CORS, worker training and promotion on a staging dataset, and the document index with the intended provider. Set per-provider spend limits in the hosting account before exposing a provider-backed service externally.

### Groq on Railway

Set `GROQ_API_KEY` in the Railway API service's secret variables. Optional `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL` overrides default to `openai/gpt-oss-20b` and `openai/gpt-oss-120b`. Provider settings stay on the API service. Keep the existing `DATABASE_URL`, `REDIS_URL`, `JWT_SECRET` and `CORS_ORIGINS` settings. Build the API with `INSTALL_AI=true` for LangGraph and MiniLM. The worker and Vercel frontend require no Groq key. Confirm workspace data may be sent to the provider before enabling this on a public service.

## Lowest-cost public portfolio rollout

Use Vercel Hobby for the noncommercial static frontend, Railway Hobby for the API and one RQ worker, a dedicated Supabase Free project for PostgreSQL with pgvector and private S3-compatible Storage, Upstash Free for Redis over TLS, and the existing Groq account. These selections keep the database, queue and artifacts outside the Railway compute bill. Free services have quota limits and no production service guarantees. Keep the Supabase project dedicated to IntelliOps because server-side S3 keys bypass Storage RLS and span its buckets. A private Cloudflare R2 Standard bucket with separately scoped keys is an alternative if you authorize R2 subscription setup. [Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Railway pricing](https://docs.railway.com/pricing/plans) · [Supabase plans](https://supabase.com/pricing) · [Supabase S3 authentication](https://supabase.com/docs/guides/storage/s3/authentication) · [Upstash pricing](https://upstash.com/pricing/redis) · [R2 pricing](https://developers.cloudflare.com/r2/pricing/)

| Service | Starting configuration | Cost assumptions |
| --- | --- | --- |
| Vercel | Hobby, personal noncommercial static site | USD 0 within plan limits |
| Railway | Hobby, one API replica and one worker replica | USD 5 monthly minimum including USD 5 usage. Free offers USD 1 of monthly usage and a 0.5 GB per-service RAM ceiling. |
| Supabase | Free, one dedicated project with pgvector and a private bucket | USD 0 within 500 MB database, 1 GB file storage and included egress. Free projects can pause after a week of inactivity. |
| Upstash | Free Redis, native TLS connection | USD 0 within 250 MB, 500,000 commands per month and 10 GB bandwidth. Validate RQ against the offered instance before launch. |
| Groq | Existing account, verified 20B and 120B model IDs | USD 0 if the account's free quota covers usage. Inspect account quota and apply a provider-side cap where available. |
| Optional R2 | Standard storage with bucket-scoped server credentials | Included allowance can cover this demo. The R2 subscription and overage terms require separate authorization. |

A planning budget is **USD 8–16 per month** before optional upgrades or provider overages. Example always-on scenarios at Railway's published rates are 0.65–1.25 GB combined mean resident RAM, 0.05–0.15 mean vCPU and 0–5 GB egress, totaling USD 7.50–15.75. These are usage assumptions, not quotes. Start with one API replica at 1 vCPU and 1.5 GB RAM, and one CPU worker at 1 vCPU and 1 GB RAM for classical models. Increase the worker to 1.5 GB when enabling LSTM and verify peak memory. These are starting limits, not billed usage. Keep the queue worker persistent while accepting training. Put limits and usage notifications on the Railway project. Minimize cross-region traffic by placing the API, worker, database and Redis in the nearest available common region. [Railway cost controls](https://docs.railway.com/pricing/cost-control) · [Railway billing](https://docs.railway.com/pricing/understanding-your-bill)

### Exact service settings

| Service | Root and build | Start and routing |
| --- | --- | --- |
| Railway API | Repository root `/`, Dockerfile builder with `/Dockerfile`, build variable `INSTALL_AI=true`. Local equivalent is `docker build --build-arg INSTALL_AI=true -t intelliops-api .`. | Leave the Start Command unset to use the Dockerfile CMD, which runs `alembic upgrade head` then Uvicorn on `0.0.0.0:${PORT:-8000}`. Set health path `/api/v1/health`, timeout 120 seconds, and generate an HTTPS domain. |
| Railway worker | Repository root `/`, same Dockerfile. Use `INSTALL_AI=false` for classical training only or `INSTALL_AI=true` to support LSTM. | Override Start Command with `python -m backend.worker`. No public domain or HTTP health path. Check worker logs and run a queued smoke job. |
| Vercel | Root `frontend`, Vite preset, Node 22, install `npm ci`, build `npm run build`, output `dist`. | Static deployment with the existing SPA rewrites. No start command. Set `VITE_API_URL` to the Railway HTTPS origin without a trailing slash. |

For new Railway services, set these in the dashboard or use the current Infrastructure as Code workflow. The repository's existing `infrastructure/railway.toml` describes API settings for services already using legacy Config as Code. Railway's current documentation says new services cannot opt into legacy Config as Code. [Railway Dockerfiles](https://docs.railway.com/builds/dockerfiles) · [Railway start commands](https://docs.railway.com/deployments/start-command) · [Railway Config as Code](https://docs.railway.com/config-as-code)

**API and worker variables**

- `DATABASE_URL` uses the Supabase session pooler URI on port 5432 for IPv4 compatibility and SQL sessions. Use `postgresql://` or `postgresql+psycopg://`, URL-encode the password, and require TLS with `sslmode=require`. Prefer `sslmode=verify-full` when the correct trusted root is installed. The migration role needs permission to create schema objects and use the vector extension. Confirm `CREATE EXTENSION IF NOT EXISTS vector` or enable vector in the dashboard. [Supabase PostgreSQL connections](https://supabase.com/docs/guides/database/connecting-to-postgres)
- `REDIS_URL` uses the same native `rediss://` URL on both services, with TLS verification enabled. Use the provider's Redis TCP username, password and port. The REST URL and token do not implement RQ's blocking queue transport. [Upstash Redis compatibility](https://upstash.com/docs/redis/overall/compatibility)
- `MODEL_S3_BUCKET` is the same private bucket name on both services. Set `MODEL_S3_ENDPOINT_URL` to the endpoint shown in the S3 settings, `AWS_DEFAULT_REGION` to the provider's S3 region, and `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` as service secrets. With Supabase, enable the S3 protocol and use its path-style endpoint, which includes `/storage/v1/s3`. API reads and worker writes must resolve the same object keys. If using R2, use the account S3 endpoint and region `auto`, with bucket-specific read and read/write tokens. Disable public bucket access in either case. [Supabase S3 authentication](https://supabase.com/docs/guides/storage/s3/authentication) · [Cloudflare R2 setup](https://developers.cloudflare.com/r2/get-started/)

**API-only variables**

- `JWT_SECRET` is a fresh high-entropy secret with at least 32 bytes.
- `CORS_ORIGINS` is a comma-separated list of exact HTTPS browser origins, without trailing slashes or a wildcard. Configure the Vercel production origin explicitly. Include a specific preview origin only during authorized staging.
- `ALLOW_PUBLIC_REGISTRATION=false` after creating the owner account. Bootstrap under a limited staging window with temporary registration, then disable it before sharing the URL. The anonymous synthetic dashboard still works.
- `INTELLIOPS_COPILOT_DAILY_LIMIT=20` and `INTELLIOPS_TRAINING_DAILY_LIMIT=3` are suggested starting global quotas. The window is 24 hours from its first request. A value of zero blocks the operation. Limits count authenticated requests before execution, including attempts that later fail. They do not replace provider or hosting spend controls. A directed request can make multiple provider calls.
- `GROQ_API_KEY` is an API-only secret. Optional `GROQ_FAST_MODEL` and `GROQ_STRONG_MODEL` use the verified defaults when omitted. No Groq variables go into Vercel or the worker.

### Deployment order and account gates

1. Sign in to GitHub, Vercel, Railway, Supabase and Upstash. Reuse the existing Groq account. Authorize the two hosts to read only the IntelliOps repository. Review and authorize Railway Hobby billing separately. For R2, authorize its subscription separately, or use the dedicated Supabase Storage bucket.
2. Create the dedicated Supabase database and private bucket. Enable vector and S3, create server credentials, and select the session pooler URI. Create a regional Upstash Free database and copy its TLS Redis URL. Store all secret values through the hosting dashboard.
3. Create the two Railway services. Deploy the API first and confirm migration, health and exact HTTPS CORS. Start the worker and queue a small classical training job. Verify it writes an artifact and the API can read it. Enable the AI worker build only when LSTM is required.
4. Import the repository in Vercel and deploy with its public API origin. Verify browser authentication, dataset and artifact isolation, a worker round trip, a synthetic policy citation and the public dashboard with registration closed. Check budget enforcement and provider spending settings before sharing the URL.
5. Public release requires explicit authorization for hosting, resource creation and billing. A local build, source push, and public CI are separate from managed deployment. Avoid enabling automatic GitHub deployments before the hosting release is authorized.
