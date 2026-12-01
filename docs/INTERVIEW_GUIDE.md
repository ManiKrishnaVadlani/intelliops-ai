# IntelliOps AI interview guide

## Foundation

1. **What business problem does IntelliOps solve?**  
   It connects sales data, demand forecasts, and stock signals so a retail analyst can review replenishment decisions.

2. **Why keep the original project?**  
   The existing engine provides tested business logic and baselines against which the new implementations can be assessed.

3. **Where do the modern API routes live?**  
   FastAPI registers the versioned routes in backend/main.py and includes a separate authentication router.

4. **Where can you inspect the API contract?**  
   FastAPI serves interactive documentation at /docs and a machine-readable contract at /openapi.json.

5. **How does the frontend find the API locally?**  
   Vite proxies requests under /api to the backend, using INTELLIOPS_PROXY_URL when supplied.

6. **How does the deployed frontend find the API?**  
   VITE_API_URL configures the external API origin at build time.

7. **How does the frontend load and refresh data?**  
   TanStack Query tracks request state and uses route and session values as query keys.

8. **Why use React Router?**  
   It gives the retail workflows distinct URLs while preserving the common workspace shell.

9. **Which chart library is used?**  
   Recharts renders demand and sales area charts within responsive containers.

10. **How is the theme selected?**  
   The initial theme follows the operating system preference, and a header button switches the theme for the current page session.

## Data engineering

11. **How many synthetic rows ship with the project?**  
   There are 2,352 observations across 196 days, six products, and two stores.

12. **How does the synthetic dataset remain reproducible?**  
   The generator uses a fixed pseudorandom seed of 120 and deterministic loop order.

13. **What uniquely identifies an observation?**  
   The combination of date, product, and store.

14. **Why does validation reject duplicate rows?**  
   Duplicate observation keys would distort sales totals and daily sequence construction.

15. **Which input formats does the dataset importer support?**  
   It accepts CSV and XLSX files up to the application limits.

16. **What does Pandas do during ingestion?**  
   It decodes the input into a frame, then the existing retail validator enforces the complete row contract.

17. **How are Excel dates normalized?**  
   The loader removes a trailing midnight timestamp before applying ISO-date validation.

18. **What are the upload bounds for datasets?**  
   The API limits bytes, expanded workbook size, and the number of observations before persistence.

19. **What values does the profile endpoint return?**  
   It returns the date range, observation count, per-column missing counts, and summary statistics for numeric fields.

20. **Why is M5 ingestion a separate concern?**  
   Its schema differs from the product, store, stock, lead-time, and promotion fields required by this importer.

## Baseline forecasts and inventory

21. **What does the last-observation baseline predict?**  
   It repeats the latest observed demand.

22. **How does the weekly seasonal baseline work?**  
   It forecasts each date using the corresponding value seven days earlier.

23. **What does seasonal rolling combine?**  
   It combines the mean of same-weekday lags with the recent seven-day mean.

24. **Where does ridge autoregression fit?**  
   It is one of four legacy baselines and learns regularized weights from historical sales features.

25. **Why require consecutive daily records?**  
   The lag positions represent exact calendar offsets and become misleading when observations have gaps.

26. **How does baseline model selection work?**  
   Validation MAE selects the model before a separate calibration window determines interval width.

27. **How does the engine measure interval coverage?**  
   It measures the fraction of held-out observations within the calibrated error band.

28. **How is reorder point computed?**  
   Projected lead-time demand is added to a safety-stock buffer and rounded up.

29. **When is stock risk critical?**  
   It is critical when on-hand inventory cannot cover predicted lead-time demand.

30. **What does the what-if simulator change?**  
   It applies changes to demand, supplier delay, and stock before recomputing the inventory metrics.

## Classical machine learning

31. **Which fitted models does ML Studio compare?**  
   Linear regression, random forest, and XGBoost alongside the four original baselines.

32. **Which predictors feed the classical models?**  
   Lagged sales, seven-day and 28-day means, and cyclical weekday terms.

33. **How does design-matrix construction avoid future leakage?**  
   The features for index i use history strictly before i and calendar information for i.

34. **What split scheme tunes model depth?**  
   Three expanding-window splits each evaluate a seven-day recursive forecast.

35. **Why predict recursively during cross-validation?**  
   At deployment time future true sales are unavailable, so each forecast enters history before the next prediction.

36. **What determines the deployed classical candidate?**  
   The lowest mean expanding-window MAE among the fitted candidates.

37. **When is the selected candidate fitted again?**  
   After evaluation, it is refit using all available rows to forecast future dates.

38. **What does WAPE measure?**  
   Total absolute error divided by total observed demand. A zero denominator yields a missing metric.

39. **What distinguishes MAE from RMSE?**  
   MAE weights error magnitudes linearly. Squaring errors gives RMSE greater sensitivity to large misses.

40. **What does the SHAP endpoint explain?**  
   It estimates contributions to the first future model prediction against a background of historical feature rows.

## Training and serving

41. **How is training scheduled?**  
   The API queues a job in Redis with RQ, and a Linux worker executes the job.

42. **What is in the Joblib artifact?**  
   The fitted estimator, history, series start date, selected model name, and evaluation scores.

43. **How does a model file become visible to inference?**  
   The worker writes a temporary file and moves it into the final artifact path after serialization succeeds.

44. **How are model jobs scoped?**  
   A job environment includes a workspace ID, which model lookup checks before returning status or loading an artifact.

45. **Why use a shared volume in Docker?**  
   The API must be able to read the artifact that the separate worker wrote.

46. **What limits artifact serving persistence?**  
   Redis job metadata expires after one day, so the current job endpoint is temporary even when the file remains.

47. **How does segmentation work?**  
   K-Means clusters standardized summaries of product-store series, including average sales, variation, and stock.

48. **What does the silhouette score measure?**  
   It compares each profile's distance to its own cluster with the distance to the nearest alternative cluster.

49. **How does Isolation Forest extend the existing anomaly page?**  
   It flags unusual aggregate product-store profiles. The existing page shows time-local unusual sales observations.

50. **Why avoid reporting classification accuracy?**  
   The dataset does not supply validated business outcome labels for a supervised classification task.

## Deep learning

51. **What does the LSTM consume?**  
   The last 28 normalized daily demand observations.

52. **What does the network emit?**  
   A dense layer maps the last recurrent output to one next-day estimate.

53. **Where are normalization statistics fitted?**  
   Only on the earliest training block for the benchmark.

54. **Which optimizer and loss are used?**  
   Adam updates weights using mean squared error on normalized demand.

55. **How are sequences batched?**  
   PyTorch wraps input windows and targets in a TensorDataset consumed by a DataLoader.

56. **What chooses the best checkpoint?**  
   The lowest validation MAE among recursive seven-day forecasts.

57. **When does early stopping occur?**  
   The loop stops after eight epochs without improvement or at the 60-epoch cap.

58. **How is the LSTM compared with classical models?**  
   Both pipelines score forecasts on the same final seven days for one benchmark series.

59. **How is CPU inference selected?**  
   Checkpoint loading uses map_location CPU and training limits PyTorch to one thread.

60. **How is the checkpoint reloaded?**  
   The code loads weights and normalization values, initializes the architecture, and runs the same recursive forecasting function.

## RAG and agents

61. **Which formats can be indexed?**  
   Text, Markdown, PDF, and DOCX files have distinct parsers.

62. **What kind of PDF is supported?**  
   The parser extracts available page text. Scanned pages require OCR as a separate step.

63. **How are documents chunked?**  
   The chunker takes 100-word windows with a stride of 80 words.

64. **Which embedding model is used?**  
   Sentence Transformers loads all-MiniLM-L6-v2 on CPU and normalizes its output.

65. **What is embedded in PostgreSQL?**  
   Each chunk is stored with a 384-dimensional vector and generated English text-search terms.

66. **How are semantic and text ranks combined?**  
   Reciprocal rank fusion boosts chunks that rank highly in either or both retrieval lists.

67. **What metadata makes citations traceable?**  
   Results include chunk ID, document ID, title, ordinal, and excerpt.

68. **What does the LangGraph branch execute?**  
   It selects from a fixed read-only tool set and collects results before the gateway is called.

69. **How are tools constrained?**  
   They use the product, dataset, and workspace already checked by the API, and execute a bounded graph.

70. **What can the MCP server access?**  
   It exposes synthetic demo analytics, product lists, forecasting, and inventory through local stdio.

## LLM gateway and evaluation

71. **How are provider tiers configured?**  
   Each tier has an OpenAI-compatible base URL, key, and model in the server environment.

72. **How does automatic routing work?**  
   Longer questions or more than two evidence sources select the strong tier. Other questions select the fast tier.

73. **When can the gateway switch tiers?**  
   Automatic routing can try the other configured tier if the preferred provider is unavailable.

74. **Which provider failures get retried?**  
   Time-outs, rate limits, and server errors receive a bounded retry.

75. **How are completion costs estimated?**  
   Input and output token counts are multiplied by configured rates per million tokens.

76. **What is part of the cache identity?**  
   The workspace, route tier, provider endpoint and model, plus the serialized messages.

77. **What does gateway tracing persist?**  
   Outcome, model, latency, usage, cost estimate, cache flag, and timestamp.

78. **Why can a trace have a missing cost?**  
   A provider quote or token usage can be unavailable.

79. **What does the contract evaluation vary?**  
   Five retail question intents run over 12 product-store series and three routing policies.

80. **What is learned from mocked provider evaluation?**  
   It measures tool evidence and transport contract behavior without establishing language-model answer quality.

## Security

81. **How are passwords stored?**  
   Argon2id turns plaintext credentials into salted password hashes.

82. **What claims are required in a session token?**  
   The token carries an issuer, subject, issued-at time, and expiry.

83. **How long is the current access token valid?**  
   One hour.

84. **Where is the frontend access token stored?**  
   React state holds it in memory for the current application session.

85. **How is tenant membership derived?**  
   The server reads the authenticated account's workspace ID from PostgreSQL.

86. **Why do private lookups return 404 across workspaces?**  
   The SQL predicates apply workspace and resource ID together, limiting disclosure of object existence.

87. **How are authentication bursts controlled?**  
   A Redis counter with expiration limits requests per client address.

88. **What prevents an assistant from buying stock?**  
   The gateway has no write tools. Approval updates a simulated database proposal.

89. **How does owner approval avoid two simultaneous approvals?**  
   The conditional update requires a pending row and reports an error if no row was updated.

90. **What reduces prompt injection exposure?**  
   Excerpts are presented as untrusted data, tool access is fixed, and generated prose has no direct side effects.

## Operations and deployment

91. **What starts the local API under Docker?**  
   The image runs Alembic at startup, then launches Uvicorn as a non-root user.

92. **What waits for service readiness?**  
   Compose uses health checks for PostgreSQL and Redis before starting dependent services.

93. **What does PostgreSQL health mean in the API?**  
   The health route succeeds after executing a simple query against the configured database.

94. **What Linux XGBoost distribution is used?**  
   The Docker image installs xgboost-cpu to reduce unnecessary GPU dependencies.

95. **How can Vercel host React deep links?**  
   The frontend configuration rewrites routes to the application entry HTML.

96. **How should Railway find the API port?**  
   The container startup uses the hosting service's PORT environment variable.

97. **What must Supabase provide for document retrieval?**  
   A PostgreSQL endpoint with the pgvector extension and permissions to apply the schema migrations.

98. **How does multi-service hosting share model artifacts?**  
   Provide a private S3-compatible bucket or a shared filesystem. Both services need consistent artifact configuration.

99. **Which tests specifically check tenant isolation?**  
   The PostgreSQL integration suite registers separate accounts and checks cross-workspace dataset and document access.

100. **What distinguishes the modern API from the legacy server?**  
   The modern app runs FastAPI, uses PostgreSQL for private data, derives authorization from JWT and role checks, and serves a React interface.

101. **What makes the provider-directed workflow different from deterministic evidence selection?**
     The provider emits structured tool calls. LangGraph executes only known read-only functions against the already-authorized dataset and series.
102. **How do saved turns remain private?**
     Conversation lookup checks the authenticated user ID and workspace ID before loading turns.
103. **What happens when Redis deletes a finished model job?**
     Its PostgreSQL version retains the evaluation and artifact reference used by inference.
104. **How can you restore a previously promoted model?**
     An owner promotes the earlier completed version for the same series. The active pointer changes transactionally.
105. **What does the KS statistic measure in the dashboard?**
     It describes the largest difference between the past and recent empirical sales distributions. Serial dependence limits inferential interpretation.
