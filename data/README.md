# Retail data

The synthetic seed is generated in `app.engine.seed` using random seed 120. It contains 196 days starting January 6, 2025, six products, two stores, and 12 complete product-store series. The seed simulates seasonality, promotions, trend, and noise. It supports demonstrations and comparative testing.

CSV and XLSX imports use the following schema. The loader validates the full file before inserting it into PostgreSQL.

| Column | Input |
| --- | --- |
| date | ISO calendar date |
| product, store, category | Nonempty strings up to 80 characters |
| sales, stock | Nonnegative whole units |
| price | Nonnegative number |
| lead_days | Integer from 1 to 180 |
| promotion | 0 or 1 |

The unique observation key is date, product, and store. Forecasting requires consecutive observed days and enough history for the selected horizon. Download the demo CSV from Datasets to use as a template. M5 has a different input schema and requires an adapter.
