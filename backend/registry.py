import hashlib
import io
import json
from datetime import date, timedelta
from uuid import UUID

from scipy.stats import ks_2samp
from sqlalchemy import text

from app.engine import daily
from backend.artifacts import load, publish
from backend.db import session
from backend.learning import infer, train


def fit_version(rows, path, algorithm):
    values = daily(rows)
    if algorithm == "lstm":
        from backend.lstm import evaluate

        checkpoint = io.BytesIO()
        score = evaluate(values, checkpoint)
        publish(
            path,
            {
                "checkpoint": checkpoint.getvalue(),
                "values": values,
                "start": rows[0]["date"],
            },
        )
        result = {"model": "LSTM", "held_out_days": 7, "scores": [score]}
        parameters = {"seed": 120, "sequence_length": 28, "optimizer": "Adam"}
    else:
        result = train(rows, path)
        parameters = {"seed": 120, "cross_validation_folds": 3, "forecast_window": 7}
    drift = ks_2samp(values[:-28], values[-28:], method="auto")
    return {
        **result,
        "parameters": parameters,
        "dataset_sha256": hashlib.sha256(
            json.dumps(rows, sort_keys=True).encode()
        ).hexdigest(),
        "monitoring": {
            "method": "two-sample KS descriptive statistic",
            "reference_count": len(values) - 28,
            "recent_count": 28,
            "statistic": float(drift.statistic),
        },
    }


def predict_version(path, horizon, algorithm):
    if algorithm != "lstm":
        return infer(path, horizon)
    from backend.lstm import infer as predict_lstm

    artifact = load(path)
    values = artifact["values"]
    start = date.fromisoformat(artifact["start"])
    result = predict_lstm(io.BytesIO(artifact["checkpoint"]), values, horizon)
    return {
        "model": "LSTM",
        "points": [
            {
                "date": (start + timedelta(days=len(values) + i)).isoformat(),
                "demand": round(value, 2),
            }
            for i, value in enumerate(result)
        ],
    }


def train_version(rows, path, version_id, algorithm="classical"):
    db_iterator = session()
    db = next(db_iterator)
    params = {"id": UUID(version_id)}
    try:
        result = fit_version(rows, path, algorithm)
        db.execute(
            text("""
            UPDATE model_versions SET status='finished',evaluation=CAST(:evaluation AS jsonb) WHERE id=:id
        """),
            {**params, "evaluation": json.dumps(result)},
        )
        db.commit()
        return result
    except Exception:
        db.rollback()
        db.execute(
            text("UPDATE model_versions SET status='failed' WHERE id=:id"), params
        )
        db.commit()
        raise
    finally:
        db_iterator.close()
