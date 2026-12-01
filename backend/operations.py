from uuid import uuid4

from sqlalchemy import text


def log_completion(db, workspace, policy, latency_ms, result=None):
    result = result or {}
    usage = result.get("usage") or {}
    db.execute(
        text("""
        INSERT INTO gateway_traces
            (id, workspace_id, policy, outcome, model, latency_ms, prompt_tokens,
             completion_tokens, estimated_cost_usd, cached, provider, error_code)
        VALUES (:id,:ws,:policy,:outcome,:model,:latency,:prompt,:completion,:cost,:cached,:provider,:error)
    """),
        {
            "id": uuid4(),
            "ws": workspace,
            "policy": policy,
            "outcome": "completed" if result else "unavailable",
            "model": result.get("model"),
            "latency": latency_ms,
            "prompt": usage.get("prompt_tokens"),
            "completion": usage.get("completion_tokens"),
            "cost": result.get("estimated_cost_usd"),
            "provider": result.get("provider"),
            "error": None if result else "provider_unavailable",
            "cached": result.get("cached", False),
        },
    )
    db.commit()
