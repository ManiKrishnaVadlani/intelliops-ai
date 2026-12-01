import os
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import gateway, knowledge
from backend.db import session
from backend.main import app


@pytest.fixture
def demo_client():
    app.dependency_overrides[session] = lambda: None
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_demo_workflows(demo_client):
    prefix = "/api/v1/datasets/demo"
    analytics = demo_client.get(prefix + "/analytics").json()
    assert analytics["observations"] == 2352
    args = {"product": "Trail Bottle", "store": "Central"}
    forecast = demo_client.get(prefix + "/forecast", params=args)
    assert forecast.status_code == 200
    assert len(forecast.json()["points"]) == 7
    longer = demo_client.get(prefix + "/forecast", params={**args, "horizon": 14})
    assert longer.status_code == 200
    assert len(longer.json()["points"]) == 14
    assert (
        demo_client.get(prefix + "/scenario", params={**args, "delay": -1}).status_code
        == 422
    )
    assert (
        demo_client.get(prefix + "/export")
        .headers["content-type"]
        .startswith("text/csv")
    )
    assert demo_client.post(prefix + "/proposals", params=args).status_code == 401


def test_document_parsing():
    assert knowledge.parse("policy.md", b"# Supplier policy") == "# Supplier policy"
    chunks = knowledge.chunk(" ".join(str(i) for i in range(110)))
    assert chunks[0].split()[-20:] == chunks[1].split()[:20]
    with pytest.raises(ValueError):
        knowledge.parse("policy.exe", b"text")


def test_gateway_retry_fallback_and_cache(monkeypatch):
    settings = {
        "fast": gateway.Provider("fast", "https://fast.invalid/v1", "fake", "small"),
        "strong": gateway.Provider(
            "strong", "https://strong.invalid/v1", "fake", "large", 1, 2
        ),
    }
    monkeypatch.setattr(gateway, "provider", settings.get)
    monkeypatch.setattr(gateway.time, "sleep", lambda _: None)
    cache = {}

    class Cache:
        get = staticmethod(cache.get)

        def setex(self, key, ttl, data):
            cache[key] = data

    monkeypatch.setattr(gateway, "redis_client", Cache)
    hosts = []

    def respond(request):
        hosts.append(request.url.host)
        if request.url.host == "fast.invalid":
            return httpx.Response(503)
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Evidence answer"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50},
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        first = gateway.complete([], "auto", "short", 0, "workspace", client)
        second = gateway.complete([], "auto", "short", 0, "workspace", client)
    assert first["attempts"] == 3
    assert first["provider"] == "strong"
    assert first["estimated_cost_usd"] == pytest.approx(0.0002)
    assert second["cached"] is True
    assert hosts == [
        "fast.invalid",
        "fast.invalid",
        "strong.invalid",
        "fast.invalid",
        "fast.invalid",
    ]


@pytest.mark.skipif(
    not os.getenv("INTELLIOPS_INTEGRATION"),
    reason="Requires local PostgreSQL and Redis",
)
def test_postgres_auth_and_isolation(monkeypatch):
    if not os.getenv("INTELLIOPS_REAL_EMBEDDINGS"):
        monkeypatch.setattr(
            knowledge,
            "embeddings",
            lambda chunks: [str([1.0] + [0.0] * 383) for _ in chunks],
        )
    prefix = "/api/v1"

    def register(client):
        payload = {
            "email": f"{uuid4()}@example.test",
            "password": "test-passphrase-123",
        }
        result = client.post(prefix + "/auth/register", json=payload)
        assert result.status_code == 201
        login = client.post(prefix + "/auth/login", json=payload)
        assert login.status_code == 200
        return {"Authorization": "Bearer " + login.json()["access_token"]}

    with TestClient(app) as client:
        assert client.get(prefix + "/health").status_code == 200
        owner, other = register(client), register(client)
        monkeypatch.setattr(
            gateway,
            "complete",
            lambda *args, **kwargs: {
                "answer": "Mocked evidence answer",
                "provider": "fixture",
                "model": "fixture",
                "latency_ms": 1,
                "usage": None,
            },
        )
        query = {"product": "Trail Bottle", "store": "Central"}
        answer = client.post(
            prefix + "/datasets/demo/copilot",
            headers=owner,
            params=query,
            data={"question": "How many units?"},
        )
        assert answer.status_code == 200, answer.text
        thread = answer.json()["conversation_id"]
        assert (
            client.get(prefix + "/conversations/" + thread, headers=owner).json()[0][
                "question"
            ]
            == "How many units?"
        )
        assert (
            client.get(prefix + "/conversations/" + thread, headers=other).status_code
            == 404
        )
        csv = client.get(prefix + "/datasets/demo/export").content
        result = client.post(
            prefix + "/datasets",
            headers=owner,
            files={"file": ("demo.csv", csv)},
            data={"title": "Test retail"},
        )
        assert result.status_code == 201
        dataset = result.json()["id"]
        assert (
            client.get(
                f"{prefix}/datasets/{dataset}/preview", headers=owner
            ).status_code
            == 200
        )
        assert (
            client.get(
                f"{prefix}/datasets/{dataset}/preview", headers=other
            ).status_code
            == 404
        )
        document = client.post(
            prefix + "/documents",
            headers=owner,
            files={"file": ("policy.txt", b"Supplier replenishment guidance")},
        )
        assert document.status_code == 201
        owner_hits = client.get(
            prefix + "/documents/search", params={"q": "supplier"}, headers=owner
        )
        assert owner_hits.json()[0]["title"] == "policy.txt"
        other_hits = client.get(
            prefix + "/documents/search", params={"q": "supplier"}, headers=other
        )
        assert other_hits.json() == []


def test_s3_model_storage_contract(monkeypatch):
    from backend import artifacts

    objects = {}

    class Storage:
        def upload_fileobj(self, stream, bucket, key):
            objects[bucket, key] = stream.read()

        def download_fileobj(self, bucket, key, stream):
            stream.write(objects[bucket, key])

    workspace, job = uuid4(), uuid4()
    monkeypatch.setenv("MODEL_S3_BUCKET", "test-bucket")
    monkeypatch.setattr(artifacts, "s3_client", Storage)
    location = artifacts.location(workspace, job)
    artifacts.publish(location, {"scores": [1, 2, 3]})
    assert ("test-bucket", f"{workspace.hex}/{job}.joblib") in objects
    assert artifacts.load(location) == {"scores": [1, 2, 3]}


def test_shap_additivity_when_installed(tmp_path):
    pytest.importorskip("shap")
    from app.engine import grouped, seed
    from backend.learning import explain, train

    rows = grouped(seed())[("Trail Bottle", "Central")]
    path = tmp_path / "fitted.joblib"
    train(rows, path)
    result = explain(path)
    assert len(result["features"]) == 10
    reconstructed = result["baseline"] + sum(
        item["contribution"] for item in result["features"]
    )
    assert reconstructed == pytest.approx(result["prediction_before_nonnegative_clip"])


def test_directed_graph_validates_provider_tools(monkeypatch):
    directed = pytest.importorskip("backend.directed")
    from app.engine import grouped, seed

    all_rows = seed()
    rows = grouped(all_rows)[("Trail Bottle", "Central")]
    prompts = []

    def mock(messages, *args, **kwargs):
        prompts.append(messages)
        if len(prompts) == 1:
            return {
                "tool_calls": [
                    {
                        "id": "1",
                        "type": "function",
                        "function": {"name": "forecast", "arguments": '{"horizon":14}'},
                    },
                    {
                        "id": "2",
                        "type": "function",
                        "function": {"name": "delete", "arguments": "{}"},
                    },
                ]
            }
        return {"answer": "Fixture answer", "model": "fixture"}

    monkeypatch.setattr(directed, "complete", mock)
    state = directed.run(
        [{"role": "user", "content": "forecast"}],
        "auto",
        "forecast",
        "fake",
        rows,
        all_rows,
        lambda _: [],
    )
    assert state["traces"] == [
        {"tool": "forecast", "status": "ok"},
        {"tool": "delete", "status": "error"},
    ]
    assert len(__import__("json").loads(prompts[-1][-2]["content"])) == 14
    assert state["reply"]["answer"] == "Fixture answer"


def test_registry_lstm_inference(tmp_path):
    pytest.importorskip("torch")
    from app.engine import grouped, seed
    from backend.registry import fit_version, predict_version

    rows = grouped(seed())[("Trail Bottle", "Central")]
    artifact = str(tmp_path / "lstm.joblib")
    evaluation = fit_version(rows, artifact, "lstm")
    assert evaluation["scores"][0]["mae"] > 0
    assert len(evaluation["dataset_sha256"]) == 64
    assert 0 <= evaluation["monitoring"]["statistic"] <= 1
    assert len(predict_version(artifact, 14, "lstm")["points"]) == 14


def test_groq_routes_keep_key_backend_only(monkeypatch):
    for tier in ("FAST", "STRONG"):
        for setting in ("BASE_URL", "API_KEY", "MODEL"):
            monkeypatch.delenv(f"LLM_{tier}_{setting}", raising=False)
        monkeypatch.delenv(f"GROQ_{tier}_MODEL", raising=False)
    fixture_key = "synthetic-provider-fixture"
    monkeypatch.setenv("GROQ_API_KEY", fixture_key)
    assert gateway.provider("fast").model == "openai/gpt-oss-20b"
    assert gateway.provider("strong").model == "openai/gpt-oss-120b"
    assert fixture_key not in repr(gateway.provider("fast"))
    monkeypatch.setenv("GROQ_FAST_MODEL", "configured-model")
    assert gateway.provider("fast").input_per_million is None


@pytest.mark.parametrize("failure", ["rate-limit", "timeout"])
def test_gateway_retries_provider_failures(monkeypatch, failure):
    config = gateway.Provider("fixture", "https://provider.invalid", "fixture", "test")
    monkeypatch.setattr(gateway, "provider", lambda _: config)
    monkeypatch.setattr(gateway.time, "sleep", lambda _: None)
    attempts = []

    def respond(request):
        attempts.append(request)
        if len(attempts) == 1:
            if failure == "timeout":
                raise httpx.ReadTimeout("fixture timeout", request=request)
            return httpx.Response(429)
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "fixture answer"}}]}
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = gateway.complete(
            [], "always-cheap", "", 0, "fixture", client, cache=False
        )
    assert result["attempts"] == 2
    assert result["answer"] == "fixture answer"


def test_deployment_limits(monkeypatch):
    from fastapi import HTTPException

    from backend import rate_limit

    category = "copilot"
    monkeypatch.setenv("INTELLIOPS_COPILOT_DAILY_LIMIT", "0")
    with pytest.raises(HTTPException) as disabled:
        rate_limit.limit_deployment(category)
    assert disabled.value.status_code == 403
    monkeypatch.setenv("INTELLIOPS_COPILOT_DAILY_LIMIT", "2")
    calls = []

    class Redis:
        def eval(self, *args):
            calls.append(args)
            return 3

    monkeypatch.setattr(rate_limit, "redis_client", Redis)
    with pytest.raises(HTTPException) as exceeded:
        rate_limit.limit_deployment(category)
    assert exceeded.value.status_code == 429
    assert calls[0][-2:] == ("intelliops:rate:deployment:copilot", 86400)


def test_free_portfolio_public_routes_without_services(monkeypatch):
    from backend import main

    monkeypatch.setattr(main, "FREE_PORTFOLIO", True)
    monkeypatch.setattr(main, "_portfolio_window", (0, 0))
    monkeypatch.setenv("INTELLIOPS_PROFILE", "free")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("REDIS_URL", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert (
            client.get("/api/v1/datasets/demo/analytics").json()["observations"] == 2352
        )
        assert client.get("/api/v1/demo/benchmark").json()["classical"]["scores"]
        assert client.post("/api/v1/auth/register").status_code == 403
        assert client.post("/api/v1/datasets/demo/models").status_code == 403
        disabled = client.post(
            "/api/v1/documents", headers={"Origin": "http://127.0.0.1:5173"}
        )
        assert disabled.status_code == 403
        assert (
            disabled.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
        )
        assert (
            client.post(
                "/api/v1/datasets/demo/copilot",
                params={
                    "product": "Trail Bottle",
                    "store": "Central",
                },
                data={"question": "Forecast demand?"},
            ).status_code
            == 401
        )
