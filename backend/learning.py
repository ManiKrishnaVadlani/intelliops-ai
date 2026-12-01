from datetime import date, timedelta

import numpy as np
from sklearn.cluster import KMeans
from sklearn.compose import TransformedTargetRegressor
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import silhouette_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from app.engine import MODELS, daily, grouped, metrics, predict
from backend.artifacts import load, publish

LAGS = (1, 2, 7, 14, 21, 28)
HORIZON = 7


def features(history, day):
    return [
        *(history[-lag] for lag in LAGS),
        np.mean(history[-7:]),
        np.mean(history[-28:]),
        np.sin(2 * np.pi * day.weekday() / 7),
        np.cos(2 * np.pi * day.weekday() / 7),
    ]


def design(values, start):
    return np.asarray(
        [
            features(values[:i], start + timedelta(days=i))
            for i in range(28, len(values))
        ]
    ), np.asarray(values[28:])


def recursive(model, history, start, horizon):
    values = list(history)
    for _ in range(horizon):
        inputs = features(values, start + timedelta(days=len(values)))
        values.append(max(0.0, float(model.predict([inputs])[0])))
    return values[-horizon:]


def train(rows, artifact):
    values = daily(rows)
    start = date.fromisoformat(rows[0]["date"])
    history, held_out = values[:-HORIZON], values[-HORIZON:]
    x, y = design(history, start)
    factories = {
        "Linear regression": [
            lambda: TransformedTargetRegressor(
                regressor=LinearRegression(), transformer=StandardScaler()
            )
        ],
        "Random forest": [
            lambda depth=depth: RandomForestRegressor(
                n_estimators=80, max_depth=depth, random_state=120, n_jobs=1
            )
            for depth in (4, 8)
        ],
        "XGBoost": [
            lambda depth=depth: XGBRegressor(
                n_estimators=80,
                max_depth=depth,
                learning_rate=0.07,
                random_state=120,
                n_jobs=1,
            )
            for depth in (2, 4)
        ],
    }
    scores = []
    candidates = {}
    splits = list(TimeSeriesSplit(n_splits=3, test_size=HORIZON).split(x))
    for name in MODELS:
        cv = []
        for _, test in splits:
            offset = int(test[0]) + 28
            cv.append(
                metrics(
                    history[offset : offset + HORIZON],
                    predict(history[:offset], name, HORIZON),
                )["mae"]
            )
        scores.append(
            {
                "model": name,
                "cv_mae": float(np.mean(cv)),
                **metrics(held_out, predict(history, name, HORIZON)),
            }
        )
    for name, options in factories.items():
        trials = []
        for factory in options:
            cv = []
            for train_idx, test_idx in splits:
                model = factory().fit(x[train_idx], y[train_idx])
                offset = int(test_idx[0]) + 28
                estimate = recursive(model, history[:offset], start, HORIZON)
                cv.append(metrics(history[offset : offset + HORIZON], estimate)["mae"])
            trials.append((float(np.mean(cv)), factory))
        score, factory = min(trials, key=lambda trial: trial[0])
        fitted = factory().fit(x, y)
        scores.append(
            {
                "model": name,
                "cv_mae": score,
                **metrics(held_out, recursive(fitted, history, start, HORIZON)),
            }
        )
        candidates[name] = factory
    winner = min(
        (item for item in scores if item["model"] in candidates),
        key=lambda item: item["cv_mae"],
    )["model"]
    full_x, full_y = design(values, start)
    model = candidates[winner]().fit(full_x, full_y)
    publish(
        str(artifact),
        {
            "model": model,
            "values": values,
            "start": start,
            "winner": winner,
            "scores": scores,
        },
    )
    return {"model": winner, "scores": scores, "held_out_days": HORIZON}


def infer(artifact, horizon):
    payload = load(str(artifact))
    start, values = payload["start"], payload["values"]
    estimates = recursive(payload["model"], values, start, horizon)
    return {
        "model": payload["winner"],
        "points": [
            {
                "date": (start + timedelta(days=len(values) + i)).isoformat(),
                "demand": round(value, 2),
            }
            for i, value in enumerate(estimates)
        ],
    }


def segments(rows):
    summaries = []
    inputs = []
    for (product, store), items in grouped(rows).items():
        sales = [item["sales"] for item in items]
        summaries.append(
            {
                "product": product,
                "store": store,
                "average_sales": round(float(np.mean(sales)), 2),
            }
        )
        inputs.append(
            [np.mean(sales), np.std(sales), np.mean([row["stock"] for row in items])]
        )
    values = StandardScaler().fit_transform(inputs)
    distinct = len(np.unique(values, axis=0))
    if len(values) < 3 or distinct < 2:
        raise ValueError(
            "Segmentation requires at least three series and two distinct profiles"
        )
    clusters = min(3, distinct, len(values) - 1)
    labels = KMeans(n_clusters=clusters, n_init=10, random_state=120).fit_predict(
        values
    )
    scores = IsolationForest(n_estimators=80, random_state=120, n_jobs=1).fit_predict(
        values
    )
    for item, label, score in zip(summaries, labels, scores):
        item.update(cluster=int(label), unusual_profile=bool(score == -1))
    return {
        "profiles": summaries,
        "silhouette": float(silhouette_score(values, labels)),
    }


FEATURE_NAMES = (
    *(f"lag_{lag}" for lag in LAGS),
    "mean_7",
    "mean_28",
    "weekday_sin",
    "weekday_cos",
)


def explain(artifact):
    import shap

    payload = load(str(artifact))
    start, values, model = payload["start"], payload["values"], payload["model"]
    training, _ = design(values, start)
    baseline = training[
        np.linspace(0, len(training) - 1, min(24, len(training)), dtype=int)
    ]
    current = np.asarray([features(values, start + timedelta(days=len(values)))])
    explainer = shap.Explainer(
        model.predict, baseline, algorithm="permutation", seed=120
    )
    result = explainer(current, max_evals=3 * (2 * len(FEATURE_NAMES) + 1))
    return {
        "baseline": float(result.base_values[0]),
        "prediction_before_nonnegative_clip": float(model.predict(current)[0]),
        "features": [
            {
                "feature": name,
                "value": float(value),
                "contribution": float(contribution),
            }
            for name, value, contribution in zip(
                FEATURE_NAMES, current[0], result.values[0]
            )
        ],
    }
