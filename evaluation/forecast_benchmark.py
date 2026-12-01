import argparse
import json
import tempfile
from pathlib import Path

from app.engine import daily, grouped, seed
from backend.learning import train


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--classical-only", action="store_true")
    args = parser.parse_args()
    rows = grouped(seed())[("Trail Bottle", "Central")]
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        classical = train(rows, root / "classical.joblib")
        lstm = None
        if not args.classical_only:
            from backend.lstm import evaluate, infer

            values = daily(rows)
            checkpoint = root / "lstm.pt"
            lstm = evaluate(values, checkpoint)
            assert len(infer(checkpoint, values, 7)) == 7
    print(
        json.dumps(
            {
                "product": "Trail Bottle",
                "store": "Central",
                "classical": classical,
                "lstm": lstm,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
