import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from app.engine import metrics

WINDOW = 28


class DemandLSTM(nn.Module):
    def __init__(self):
        super().__init__()
        self.recurrent = nn.LSTM(1, 16, batch_first=True)
        self.output = nn.Linear(16, 1)

    def forward(self, sequence):
        features, _ = self.recurrent(sequence)
        return self.output(features[:, -1]).squeeze(-1)


def rollout(model, history, horizon, center, scale):
    values = list(history)
    model.eval()
    with torch.inference_mode():
        for _ in range(horizon):
            inputs = torch.tensor(
                (np.asarray(values[-WINDOW:]) - center) / scale, dtype=torch.float32
            ).reshape(1, WINDOW, 1)
            values.append(max(0.0, float(model(inputs)[0]) * scale + center))
    return values[-horizon:]


def evaluate(values, checkpoint, horizon=7):
    torch.manual_seed(120)
    torch.set_num_threads(1)
    train, validation, test = (
        values[: -2 * horizon],
        values[-2 * horizon : -horizon],
        values[-horizon:],
    )
    center, scale = float(np.mean(train)), max(float(np.std(train)), 1.0)
    normalized = torch.tensor((np.asarray(train) - center) / scale, dtype=torch.float32)
    x = torch.stack(
        [normalized[i - WINDOW : i] for i in range(WINDOW, len(train))]
    ).unsqueeze(-1)
    loader = DataLoader(
        TensorDataset(x, normalized[WINDOW:]),
        batch_size=16,
        shuffle=True,
        generator=torch.Generator().manual_seed(120),
    )
    model = DemandLSTM()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.008)
    loss_fn = nn.MSELoss()
    best, stale, state = float("inf"), 0, None
    for epoch in range(60):
        model.train()
        for inputs, targets in loader:
            optimizer.zero_grad()
            loss_fn(model(inputs), targets).backward()
            optimizer.step()
        score = metrics(validation, rollout(model, train, horizon, center, scale))[
            "mae"
        ]
        if score < best:
            best, stale = score, 0
            state = {
                key: value.detach().clone() for key, value in model.state_dict().items()
            }
        else:
            stale += 1
            if stale >= 8:
                break
    model.load_state_dict(state)
    test_predictions = rollout(model, values[:-horizon], horizon, center, scale)
    torch.save({"weights": state, "center": center, "scale": scale}, checkpoint)
    return {
        "model": "LSTM",
        "validation_mae": best,
        "epochs": epoch + 1,
        **metrics(test, test_predictions),
    }


def infer(checkpoint, history, horizon):
    payload = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model = DemandLSTM()
    model.load_state_dict(payload["weights"])
    return rollout(model, history, horizon, payload["center"], payload["scale"])
