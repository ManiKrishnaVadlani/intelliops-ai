# Model artifacts

The Docker worker writes private Joblib files under its configured model artifact directory. In local Compose this is a named volume shared with the API. Only files created by the trusted training worker may be loaded. The LSTM benchmark uses a temporary PyTorch checkpoint with weights-only loading. Benchmark evaluation outputs belong in `evaluation/`.
