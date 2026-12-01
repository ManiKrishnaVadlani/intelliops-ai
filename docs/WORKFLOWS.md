# Agent and model workflows

## Copilot

The Copilot offers deterministic evidence selection and provider-directed tools. Both modes use a configured provider to write the answer. The provider-directed mode sends OpenAI-compatible function schemas and runs the returned calls through LangGraph. The graph can execute three batches of up to three read-only calls. A final provider call runs with the tools disabled. The graph has a 30-second orchestration budget and provider calls have bounded HTTP timeouts.

The selected dataset, product, and store come from the authorized request. Tool arguments cannot replace those identifiers. Scenario inputs and forecast horizons have bounded schemas. Workspace documents are untrusted input. Approval and model promotion remain separate authenticated user actions. Saved conversations are scoped to the signed-in user and workspace. Copilot sends up to six previous turns in provider-directed mode. The history panel shows saved answers, excerpts, and tool status.

The public dashboard serves the existing deterministic synthetic data and baseline forecasts without provider credentials. Copilot needs a provider that supports the configured chat API and, for provider-directed mode, structured function calls.

## Model registry

Each training request creates a workspace-scoped PostgreSQL version and dispatches it to the Redis worker. Completed and failed runs are stored outside Redis. A completed version retains dataset, series, algorithm, measured scores, training settings, a content hash, and the private artifact location. Local Compose uses a shared volume. Managed services can use the same private S3-compatible bucket. Re-running training creates a new version. A workspace owner can promote a completed version and restore a previous one by promoting it again. The promoted forecast is available through `GET /api/v1/datasets/{dataset}/active-model`.

Classical training uses chronological validation. The CPU LSTM preserves the existing early-stopping and test windows. Set `INSTALL_AI=true` on both API and worker builds to use the LSTM queue in containers. SHAP explanations apply to classical models. ML Studio displays held-out model scores and the two-sample KS statistic comparing the most recent 28 observations with earlier sales. The statistic is descriptive because daily sales can be serially correlated. Use a fresh labeled production batch before drawing conclusions about ongoing accuracy.

## Evaluation

Run `python -m evaluation.agent_contract` for the original deterministic evidence and mocked provider contract. Provider-directed tool execution has a separate mocked-response test. The registry tests train and reload the actual CPU LSTM. Run `python -m evaluation.rag_metrics judgments.json` to score labeled document IDs and manually supported citation IDs. Each array element supplies `id`, `ranked_ids`, `relevant_ids`, and optionally `cited_ids` and `supported_citation_ids`. The scorer reports recall at the returned depth, reciprocal rank, and citation precision. Live answer relevance and faithfulness evaluation require labeled examples and a separate provider-backed run.

PostgreSQL gateway traces include provider tier, model, elapsed time, token usage, estimated cost, cache state and failure code. For directed runs token and cost fields reflect the final provider response. Configure provider pricing to obtain estimates.
