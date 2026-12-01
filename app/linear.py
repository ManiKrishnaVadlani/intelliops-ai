"""Small ridge autoregressor for the dependency-free local demo."""
from statistics import mean, pstdev


def features(history, index):
    return [history[index - 1], history[index - 7], mean(history[index - 7:index]), index % 7 in (5, 6)]


def fit(history):
    examples = [features(history, index) for index in range(7, len(history))]
    targets = history[7:]
    columns = list(zip(*examples))
    centers = [mean(column) for column in columns]
    scales = [pstdev(column) or 1 for column in columns]
    center = mean(targets)

    def normalize(row):
        return [(value - average) / scale for value, average, scale in zip(row, centers, scales)]

    normalized = [normalize(row) for row in examples]
    residuals = [target - center for target in targets]
    weights = [0.0] * len(columns)
    for _ in range(12):
        for feature, column in enumerate(zip(*normalized)):
            previous = weights[feature]
            numerator = sum(value * (residual + previous * value) for value, residual in zip(column, residuals))
            weight = numerator / (sum(value * value for value in column) + len(targets) * .1)
            residuals = [residual + (previous - weight) * value for value, residual in zip(column, residuals)]
            weights[feature] = weight

    def estimate(row):
        return max(0, center + sum(weight * value for weight, value in zip(weights, normalize(row))))

    return estimate

