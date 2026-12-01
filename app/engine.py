"""Deterministic retail demo and chronological demand backtesting."""
import csv
import io
import math
import random
from collections import defaultdict
from datetime import date, timedelta
from statistics import mean, median, stdev

from app.linear import features, fit

FIELDS = ("date", "product", "store", "category", "sales", "price", "stock", "lead_days", "promotion")
MODELS = ("Last observation", "Weekly seasonal", "Seasonal rolling", "Ridge autoregression")


def seed():
    rng = random.Random(120)
    rows = []
    for offset in range(196):
        day = date(2025, 1, 6) + timedelta(days=offset)
        for product, category, base, price in (
            ("Trail Bottle", "Outdoors", 24, 18), ("Canvas Tote", "Accessories", 17, 15),
            ("Desk Lamp", "Home", 9, 45), ("Travel Mug", "Outdoors", 31, 22),
            ("Linen Cushion", "Home", 13, 32), ("Packing Cube", "Accessories", 19, 20),
        ):
            for store in ("Central", "Riverside"):
                promo = rng.random() < .09
                sales = max(0, round(base * (1 + .21 * (day.weekday() >= 5) + .28 * promo)
                                     + offset / 34 - 4 * (store == "Riverside") + rng.gauss(0, 3)))
                stock = max(0, round(base * rng.uniform(1.5, 16)))
                rows.append(dict(zip(FIELDS, (day.isoformat(), product, store, category,
                                              sales, price, stock, rng.randint(3, 9), int(promo)))))
    return rows


def parse_csv(raw):
    reader = csv.DictReader(io.StringIO(raw, newline=""))
    if not set(FIELDS).issubset(reader.fieldnames or []):
        raise ValueError("Required columns: " + ", ".join(FIELDS))
    rows, keys = [], set()
    for line, item in enumerate(reader, 2):
        try:
            item = {key: item[key].strip() for key in FIELDS}
            item["date"] = date.fromisoformat(item["date"]).isoformat()
            for key in ("sales", "stock", "lead_days", "promotion"):
                item[key] = int(item[key])
            item["price"] = float(item["price"])
            values = [item[key] for key in ("sales", "stock", "price", "lead_days")]
            if any(not 0 <= value <= 10_000_000 for value in values):
                raise ValueError()
            if not all(0 < len(item[key]) <= 80 for key in ("product", "store", "category")):
                raise ValueError()
            if item["promotion"] not in (0, 1) or not 1 <= item["lead_days"] <= 180:
                raise ValueError()
            key = tuple(item[field] for field in ("date", "product", "store"))
            if key in keys:
                raise ValueError("Duplicate date/product/store")
            keys.add(key)
        except (AttributeError, ValueError, TypeError) as error:
            raise ValueError(f"Invalid or duplicate retail data on line {line}") from error
        rows.append(item)
    if not rows:
        raise ValueError("The CSV contains no observations")
    return sorted(rows, key=lambda item: item["date"])


def csv_bytes(rows, fields=FIELDS):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: "'" + value if isinstance(value, str) and value.startswith(
            ("=", "+", "-", "@", "\t", "\r")) else value for key, value in row.items()})
    return output.getvalue().encode("utf-8")


def grouped(rows):
    series = defaultdict(list)
    for row in rows:
        series[(row["product"], row["store"])].append(row)
    return {key: sorted(value, key=lambda row: row["date"]) for key, value in series.items()}


def predict(history, model, horizon):
    history = list(history)
    estimator = fit(history) if model == MODELS[3] else None
    result = []
    for _ in range(horizon):
        if model == MODELS[0]:
            value = history[-1]
        elif model == MODELS[1]:
            value = history[-7]
        elif estimator is not None:
            value = estimator(features(history, len(history)))
        else:
            weekly = history[-7::-7][:4]
            value = .75 * mean(weekly) + .25 * mean(history[-7:])
        history.append(value)
        result.append(value)
    return result


def metrics(actual, predicted):
    errors = [estimate - observed for observed, estimate in zip(actual, predicted)]
    mse = mean(error ** 2 for error in errors)
    absolute = sum(abs(error) for error in errors)
    return dict(mae=absolute / len(errors), mse=mse, rmse=math.sqrt(mse),
                wape=absolute / sum(actual) if sum(actual) else None, bias=mean(errors))


def daily(rows):
    observed = {date.fromisoformat(row["date"]): row["sales"] for row in rows}
    first = min(observed)
    count = (max(observed) - first).days + 1
    if count != len(observed) or count < 84:
        raise ValueError("Forecasting requires at least 84 consecutive daily records")
    return [observed[first + timedelta(days=index)] for index in range(count)]


def backtest(values, horizon):
    # Validation selects the model, calibration estimates interval width, test reports quality.
    split = len(values) - 3 * horizon
    if split < 28:
        raise ValueError(f"A {horizon}-day forecast requires {28 + 3 * horizon} daily records")
    validation = values[split:split + horizon]
    calibration = values[split + horizon:split + 2 * horizon]
    held_out = values[-horizon:]
    comparisons = []
    for model in MODELS:
        validation_metrics = metrics(validation, predict(values[:split], model, horizon))
        test_metrics = metrics(held_out, predict(values[:-horizon], model, horizon))
        comparisons.append(dict(model=model, validation=validation_metrics, test=test_metrics))
    winner = min(comparisons, key=lambda row: row["validation"]["mae"])["model"]
    estimates = predict(values[:split + horizon], winner, horizon)
    residuals = sorted(abs(left - right) for left, right in zip(calibration, estimates))
    width = residuals[min(len(residuals), math.ceil(.9 * (len(residuals) + 1))) - 1]
    test_point = predict(values[:-horizon], winner, horizon)
    coverage = mean(abs(a - b) <= width for a, b in zip(held_out, test_point))
    return winner, comparisons, width, coverage


def forecast(rows, horizon):
    if horizon not in (7, 14, 30):
        raise ValueError("Choose a horizon of 7, 14 or 30 days")
    values = daily(rows)
    model, comparisons, width, coverage = backtest(values, horizon)
    last = date.fromisoformat(rows[-1]["date"])
    points = [
        dict(date=(last + timedelta(days=index)).isoformat(), demand=round(value, 2),
             low=round(max(0, value - width), 2), high=round(value + width, 2))
        for index, value in enumerate(predict(values, model, horizon), 1)
    ]
    return dict(model=model, comparisons=comparisons, coverage=coverage, points=points,
                history=[dict(date=row["date"], demand=row["sales"]) for row in rows[-35:]])


def inventory(rows, demand_change=0, delay=0, stock_change=0):
    last = rows[-1]
    values = daily(rows)
    model, _, _, _ = backtest(values, 7)
    rate = mean(predict(values, model, 7)) * (1 + demand_change / 100)
    stock = max(0, last["stock"] + stock_change)
    lead = last["lead_days"] + delay
    safety = math.ceil(1.65 * stdev(values[-28:]) * math.sqrt(lead))
    reorder_point = math.ceil(rate * lead + safety)
    quantity = max(0, math.ceil(rate * (lead + 7) + safety - stock)) if stock <= reorder_point else 0
    risk = ("Critical" if stock < rate * lead else "High" if stock <= reorder_point
            else "Overstock" if stock > rate * (lead + 21) + safety else "Healthy")
    return dict(product=last["product"], store=last["store"], stock=stock, lead_days=lead,
                demand=round(rate, 2), safety_stock=safety, reorder_point=reorder_point,
                reorder_qty=quantity, risk=risk, days_remaining=round(stock / rate, 1) if rate else None)


def analytics(rows):
    trend, categories, stores = defaultdict(int), defaultdict(int), defaultdict(int)
    anomalies = []
    for row in rows:
        trend[row["date"]] += row["sales"]
        categories[row["category"]] += row["sales"]
        stores[row["store"]] += row["sales"]
    for series in grouped(rows).values():
        for index, row in enumerate(series[28:], 28):
            window = [record["sales"] for record in series[index - 28:index]]
            center = median(window)
            mad = median(abs(value - center) for value in window)
            score = .6745 * (row["sales"] - center) / max(mad, 1)
            if abs(score) >= 3.5:
                anomalies.append(dict(product=row["product"], store=row["store"], date=row["date"],
                                      sales=row["sales"], typical=center, score=round(score, 2)))
    points = [dict(date=day, demand=quantity) for day, quantity in sorted(trend.items())]
    return dict(total_sales=sum(trend.values()), products=len({row["product"] for row in rows}),
                observations=len(rows), stores=dict(stores), categories=dict(categories), trend=points,
                anomalies=sorted(anomalies, key=lambda row: abs(row["score"]), reverse=True))

