"""Offline agent and routing contract tests. Mock LLM replies exercise transport only."""

import json
import time
from collections import Counter
from unittest.mock import patch

import httpx

from app.engine import grouped, seed
from backend.agent import gather
from backend.gateway import Provider, complete


class MemoryCache:
    def __init__(self):
        self.entries = {}

    def get(self, key):
        return self.entries.get(key)

    def setex(self, key, ttl, value):
        self.entries[key] = value


def cases():
    all_rows = seed()
    for (product, store), rows in grouped(all_rows).items():
        for intent, extra in (
            ("Forecast next week", None),
            ("Summarize category sales", "sales"),
            ("Find unusual units sold", "anomalies"),
            ("Check simulated reorder needs", None),
            ("Find supplier lead-time policy", None),
        ):
            yield f"{intent} for {product} at {store}", rows, all_rows, extra


def validate(result, rows, extra):
    evidence = result["evidence"]
    wanted = {"product", "demand", "stock", "policies"}
    if extra:
        wanted.add(extra)
    return (
        set(result["plan"]) == wanted
        and evidence["product"]["product"] == rows[-1]["product"]
        and evidence["product"]["store"] == rows[-1]["store"]
        and len(evidence["demand"]) == 7
        and all(point["demand"] >= 0 for point in evidence["demand"])
        and evidence["stock"]["stock"] == rows[-1]["stock"]
        and evidence["stock"]["reorder_qty"] >= 0
        and evidence["policies"][0]["title"] == "Synthetic supplier handbook"
    )


def run():
    outcomes = {}
    results = []
    for question, rows, all_rows, extra in cases():
        result = gather(
            question,
            rows,
            all_rows,
            lambda _: [
                {
                    "title": "Synthetic supplier handbook",
                    "excerpt": "Review any simulated reorder.",
                }
            ],
        )
        results.append((question, result, validate(result, rows, extra)))
    settings = {
        tier: Provider(tier, f"https://{tier}.invalid/v1", "dummy", tier)
        for tier in ("fast", "strong")
    }

    def reply(request):
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({"fixture_model": body["model"]})
                        }
                    }
                ],
                "usage": {"prompt_tokens": 11, "completion_tokens": 5},
            },
        )

    for policy in ("always-cheap", "always-strong", "auto"):
        counts = Counter()
        started = time.perf_counter()
        cache = MemoryCache()
        with (
            patch("backend.gateway.provider", settings.get),
            patch("backend.gateway.redis_client", return_value=cache),
            httpx.Client(transport=httpx.MockTransport(reply)) as client,
        ):
            for question, evidence, valid in results:
                response = complete(
                    [
                        {
                            "role": "user",
                            "content": json.dumps(
                                {"question": question, "evidence": evidence}
                            ),
                        }
                    ],
                    policy,
                    question,
                    len(evidence["evidence"]["policies"]),
                    "fixture",
                    client,
                )
                target = (
                    "strong"
                    if policy == "always-strong"
                    or (policy == "auto" and len(evidence["evidence"]["policies"]) > 2)
                    else "fast"
                )
                counts["route_match"] += response["provider"] == target
                counts["valid_response"] += (
                    json.loads(response["answer"])["fixture_model"] == target
                )
                counts["evidence_contract"] += valid
                counts["fixture_tokens"] += (
                    response["usage"]["prompt_tokens"]
                    + response["usage"]["completion_tokens"]
                )
        outcomes[policy] = {
            "tasks": len(results),
            **counts,
            "total_mock_gateway_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    return outcomes


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
