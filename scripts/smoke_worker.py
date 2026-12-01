import os
import time
from uuid import uuid4

import httpx


def main():
    base = os.getenv("INTELLIOPS_PROXY_URL", "http://127.0.0.1:8000")
    with httpx.Client(base_url=base + "/api/v1", timeout=5) as client:
        response = client.post(
            "/auth/register",
            json={
                "email": f"worker-smoke-{uuid4()}@example.test",
                "password": uuid4().hex,
            },
        )
        response.raise_for_status()
        client.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        run = client.post(
            "/datasets/demo/models",
            params={"product": "Trail Bottle", "store": "Central"},
        )
        run.raise_for_status()
        job = run.json()["id"]
        for _ in range(60):
            response = client.get(f"/models/{job}")
            response.raise_for_status()
            result = response.json()
            if result["status"] == "finished":
                assert len(result["prediction"]["points"]) == 7
                assert len(result["evaluation"]["scores"]) == 7
                versions = client.get("/model-versions").json()
                assert any(
                    version["id"] == job and version["status"] == "finished"
                    for version in versions
                )
                client.post(f"/model-versions/{job}/promote").raise_for_status()
                promoted = client.get(
                    "/datasets/demo/active-model",
                    params={"product": "Trail Bottle", "store": "Central"},
                )
                assert promoted.status_code == 200 and promoted.json()["id"] == job
                another = client.post(
                    "/auth/register",
                    json={
                        "email": f"worker-smoke-other-{uuid4()}@example.test",
                        "password": uuid4().hex,
                    },
                )
                another.raise_for_status()
                outsider = {"Authorization": "Bearer " + another.json()["access_token"]}
                assert client.get(f"/models/{job}", headers=outsider).status_code == 404
                assert (
                    client.post(
                        f"/model-versions/{job}/promote", headers=outsider
                    ).status_code
                    == 404
                )
                print(
                    "Worker, durable registry, promotion, inference, and artifact isolation passed."
                )
                return
            if result["status"] in ("stopped", "canceled", "failed"):
                raise RuntimeError("Model job ended with status " + result["status"])
            time.sleep(1)
    raise TimeoutError("Model job did not finish within 60 seconds")


if __name__ == "__main__":
    main()
