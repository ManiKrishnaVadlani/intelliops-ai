# Zero-cost portfolio deployment

The default public profile uses **Vercel Hobby + one Render Free Docker web service**. It works with no database, Redis, storage, provider credentials, or visitor accounts. No trials or payment methods are part of the setup. Render gives a workspace 750 Free instance hours per month and a Free web service 512 MB RAM and 0.1 CPU. It sleeps after 15 idle minutes and can take about a minute to wake. Without a payment method, Render suspends services or disables builds at the applicable limits. Vercel Hobby is for personal, noncommercial use. [Render Free](https://render.com/docs/free) | [Render compute plans](https://render.com/docs/compute-plans) | [Vercel Hobby](https://vercel.com/docs/plans/hobby)

## What visitors can use

Synthetic sales analytics, demand forecasting, inventory risk and reorder calculations, anomaly review, and what-if simulations are calculated by the existing retail engine. ML Studio shows the recorded offline model comparison and labels it as such. Read the architecture through the link in that view. The public baseline forecast does not require a downloadable model artifact.

The free API does not expose signup, arbitrary uploads, document indexing and retrieval, promotions, or training. Full local Docker retains PostgreSQL/pgvector RAG, private workspace features, artifact serving, classical and CPU LSTM training, and the Redis worker. The lightweight image omits pandas, PyTorch, model weights, scikit-learn, XGBoost, and worker packages. Qdrant documents a 384-dimensional ONNX MiniLM through FastEmbed as a viable candidate. This release leaves ONNX and cloud retrieval disabled until memory and embedding compatibility are verified with the intended corpus. It does not use lexical results in place of vector retrieval. [FastEmbed model and runtime](https://qdrant.tech/documentation/tutorials-develop/search-as-you-type/)

## Dashboard actions for launch

1. Sign in to Render and connect GitHub with access limited to **ManiKrishnaVadlani/intelliops-ai**. Choose **New > Web Service**, branch **main**, language **Docker**, instance **Free**, root at repository top level, Dockerfile path **./Dockerfile.free**. Leave Docker Command unset to use the image CMD. Set health check **/api/v1/health**. Do not add a payment method, worker, persistent disk, or paid service. [Render web services](https://render.com/docs/web-services) | [Render Docker](https://render.com/hosting/docker)
2. Create a new Vercel **Hobby** project from the same GitHub repository. Use root **frontend**, framework **Vite**, Node.js **22.x**, install **npm ci**, build **npm run build**, output **dist**. Set **VITE_FREE_PORTFOLIO=true** and **VITE_API_URL** to the exact Render HTTPS origin without a trailing slash.
3. In Render, set **CORS_ORIGINS** to the exact Vercel HTTPS origin without a trailing slash and redeploy. Keep the existing Vercel SPA rewrites. Check the dashboard, forecasts, scenarios and ML Studio from the public Vercel URL. Allow for Render cold starts and use normal user traffic only. The anonymous site has no LLM or cloud data-service dependency.

The image sets **INTELLIOPS_PROFILE=free**. Its start command is **uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --limit-concurrency 16 --no-access-log**, preceded by **alembic upgrade head** only when a database URL is present. Local equivalent:

```powershell
docker build -f Dockerfile.free -t intelliops-free .
docker run --rm --memory 512m --cpus 0.1 -p 127.0.0.1:8015:8000 intelliops-free
$env:VITE_FREE_PORTFOLIO='true'
$env:INTELLIOPS_PROXY_URL='http://127.0.0.1:8015'
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev
```

## Optional operator-only live AI

Leave this off for the default recruiter demo. Enable it only after confirming that the dedicated service accounts are on recurring free plans with paid upgrades disabled and the existing Groq project has free-only usage. Render can suspend Free services for high outbound traffic. Supabase Free has a 500 MB database and 1 GB storage allowance and can pause after a week of inactivity. Upstash Free lists 250 MB and 500,000 monthly commands. Check Groq model and account quotas in its dashboard. [Supabase pricing](https://supabase.com/pricing) | [Upstash pricing](https://upstash.com/pricing/redis) | [Groq limits](https://console.groq.com/docs/rate-limits)

- Use a dedicated Supabase Free project with vector enabled and a TLS PostgreSQL session-pooler URI as **DATABASE_URL**. The startup migration runs through revision 0005. Set **REDIS_URL** to the Upstash native **rediss://** URL. Its HTTP REST endpoint is a different protocol.
- Set a fresh **JWT_SECRET**, **GROQ_API_KEY**, and **INTELLIOPS_COPILOT_DAILY_LIMIT=3** in Render only. Optional **GROQ_FAST_MODEL** overrides the default fast Groq model. Keep the key, Redis URL and database URI out of Vercel. No private artifact bucket is needed for this profile.
- Provision the single operator through the existing local registration flow against the dedicated database and Redis before enabling the public endpoint. Run the full API bound to loopback with those service environment variables, the same JWT secret, and **INTELLIOPS_PROFILE** unset. Register with the local account form and stop that bootstrap instance. The hosted free profile blocks signup even if a registration flag is set.
- Operator AI accepts only the synthetic demo dataset and questions up to 400 characters. It uses the fast tier, one provider attempt per turn, up to 400 completion tokens per call, and at most two tool rounds plus a final answer under a 20-second orchestration budget. The deployment daily limit defaults to zero. Invalid or missing service settings surface errors. The anonymous analytics and forecast endpoints continue to work after database or Redis loss on an already-running process.

No Render, Vercel, Supabase, or Upstash service was provisioned in this execution. Account connection, service URLs and hosted TLS checks remain launch gates.

## Local verification

The Docker image was 356,087,444 bytes. In Docker with a 512 MiB memory cap and a 0.1 CPU limit, first process start to Uvicorn readiness took 34.38 seconds. The credential-free browser test verified 2,352 observations, the 14-day forecast and the recorded LSTM benchmark. After that run Docker reported 61.26 MiB resident usage, 75.94 MiB cgroup peak and a 0.24% instantaneous CPU reading. These are local measurements, and Render wake-up times depend on its scheduling and routing. The initial short readiness probe expired before the app finished starting. The later browser check passed. Accept service suspension or a blocked build when quotas are reached. If a provider prompts for payment or a paid tier, exit setup.

With local PostgreSQL and Redis attached, startup including the migration check took 51.15 seconds. An authenticated Groq inventory question took 18.28 seconds and returned the computed 178 on hand and 242 to reorder. The inventory tool and saved conversation were verified. The capped container recorded 117.63 MiB peak cgroup memory. This used local PostgreSQL and Redis and live Groq. Hosted Supabase and Upstash connectivity remain unverified.

## Production API origin

The public portfolio hostname `intelliops-ai-nine.vercel.app` uses `https://intelliops-ai.onrender.com` directly. Other installations, local development and previews continue to use `VITE_API_URL` or the local Vite proxy. Keep the Vercel environment value set to the exact `.onrender.com` origin for previews. Vite captures that value at build time, so changing it requires a new frontend build.

The Render API allows the exact Vercel origin. Anonymous reads send no Authorization or Content-Type header and normally need no preflight. Browser-level fetch failure can indicate CORS, DNS or a network problem. The client distinguishes those failures from timeouts, plain gateway failures and structured API errors. Free-mode reads can retry once after a timeout or an unstructured HTTP 502, 503 or 504. Writes are not retried automatically.
