import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from typing import Literal

import httpx
from fastapi import HTTPException
from redis.exceptions import RedisError

from backend.rate_limit import redis_client

Policy = Literal["always-cheap", "always-strong", "auto"]
GROQ_BASE = "https://api.groq.com/openai/v1"
GROQ_TIERS = {
    "fast": ("openai/gpt-oss-20b", 0.17, 0.36),
    "strong": ("openai/gpt-oss-120b", 0.33, 0.71),
}


@dataclass(frozen=True)
class Provider:
    name: str
    base: str
    key: str = field(repr=False)
    model: str
    input_per_million: float | None = None
    output_per_million: float | None = None


def route(policy, question, sources):
    if policy == "always-cheap":
        return "fast", "Fast tier selected by policy"
    if policy == "always-strong":
        return "strong", "Strong tier selected by policy"
    if sources > 2 or len(question) > 450:
        return "strong", "Multiple sources or a long question require synthesis"
    return "fast", "Short question with a limited evidence set"


def provider(tier):
    prefix = "LLM_" + tier.upper() + "_"
    base, key, model = (
        os.getenv(prefix + field) for field in ("BASE_URL", "API_KEY", "MODEL")
    )
    if not any((base, key, model)):
        groq_key = os.getenv("GROQ_API_KEY")
        if not groq_key:
            return None
        default_model, input_price, output_price = GROQ_TIERS[tier]
        configured_model = os.getenv("GROQ_" + tier.upper() + "_MODEL") or default_model
        if configured_model != default_model:
            input_price = output_price = None
        return Provider(
            "groq", GROQ_BASE, groq_key, configured_model, input_price, output_price
        )
    if not all((base, key, model)):
        return None

    def quote(field):
        value = os.getenv(prefix + field)
        return float(value) if value else None

    return Provider(
        tier,
        base.rstrip("/"),
        key,
        model,
        quote("INPUT_PER_MILLION"),
        quote("OUTPUT_PER_MILLION"),
    )


class GatewayUnavailable(Exception):
    pass


def complete(
    messages,
    policy,
    question,
    sources,
    workspace,
    client=None,
    *,
    tools=None,
    cache=True,
    deadline=None,
):
    tier, reason = route(policy, question, sources)
    started = time.perf_counter()
    configurations = [provider(tier)]
    if policy == "auto":
        configurations.append(provider("fast" if tier == "strong" else "strong"))
    if not any(configurations):
        raise GatewayUnavailable(
            "No authorized provider configured for this routing policy"
        )
    own_client = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(12, connect=3))
    attempts = 0
    free_profile = os.getenv("INTELLIOPS_PROFILE") == "free"
    try:
        for config in filter(None, configurations):
            encoded = json.dumps(
                [workspace, tier, config.name, config.base, config.model, messages],
                sort_keys=True,
            ).encode()
            key = "intelliops:llm:" + hashlib.sha256(encoded).hexdigest()
            try:
                cached = redis_client().get(key) if cache and not tools else None
                if cached:
                    return {
                        **json.loads(cached),
                        "cached": True,
                        "attempts": attempts,
                        "usage": None,
                        "estimated_cost_usd": 0,
                        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                    }
            except (RedisError, HTTPException):
                pass
            for attempt in range(1 if free_profile else 2):
                remaining = deadline - time.monotonic() if deadline is not None else 12
                if remaining <= 0:
                    raise GatewayUnavailable("Provider time budget exceeded")
                attempts += 1
                try:
                    response = client.post(
                        config.base + "/chat/completions",
                        headers={"Authorization": "Bearer " + config.key},
                        timeout=min(remaining, 12),
                        json={
                            "model": config.model,
                            "messages": messages,
                            **(
                                {
                                    "max_completion_tokens": 400
                                    if free_profile
                                    else 800,
                                    "reasoning_effort": "low",
                                }
                                if config.base == GROQ_BASE
                                and config.model.startswith("openai/gpt-oss-")
                                else {"max_tokens": 400 if free_profile else 500}
                            ),
                            **(
                                {"tools": tools, "tool_choice": "auto"} if tools else {}
                            ),
                        },
                    )
                    if (
                        response.status_code in (408, 429)
                        or response.status_code >= 500
                    ):
                        raise httpx.RequestError("Transient provider failure")
                    response.raise_for_status()
                    data = response.json()
                    usage = data.get("usage") or {}
                    cost = None
                    if (
                        config.input_per_million is not None
                        and config.output_per_million is not None
                        and isinstance(usage.get("prompt_tokens"), int)
                        and isinstance(usage.get("completion_tokens"), int)
                    ):
                        cost = (
                            usage["prompt_tokens"] * config.input_per_million
                            + usage["completion_tokens"] * config.output_per_million
                        ) / 1_000_000
                    message = data["choices"][0]["message"]
                    content = message.get("content")
                    calls = message.get("tool_calls")
                    if tools and calls:
                        if not isinstance(calls, list) or len(calls) > 3:
                            break
                        normalized = []
                        for call in calls:
                            call_id = call["id"]
                            fn = call["function"]
                            name, arguments = fn["name"], fn["arguments"]
                            if not all(
                                isinstance(item, str) and 0 < len(item) <= bound
                                for item, bound in (
                                    (call_id, 128),
                                    (name, 80),
                                    (arguments, 2048),
                                )
                            ):
                                raise ValueError("Malformed tool call")
                            normalized.append(
                                {
                                    "id": call_id,
                                    "type": "function",
                                    "function": {"name": name, "arguments": arguments},
                                }
                            )
                        return {
                            "tool_calls": normalized,
                            "provider": config.name,
                            "model": config.model,
                            "usage": usage or None,
                            "estimated_cost_usd": cost,
                            "attempts": attempts,
                        }
                    if not isinstance(content, str) or not content.strip():
                        break
                except httpx.RequestError:
                    if attempt == 0:
                        time.sleep(0.25)
                    continue
                except (
                    httpx.HTTPStatusError,
                    KeyError,
                    ValueError,
                    IndexError,
                    TypeError,
                ):
                    break
                result = {
                    "answer": content,
                    "provider": config.name,
                    "model": config.model,
                    "selected_tier": tier,
                    "reason": reason,
                }
                try:
                    if cache and not tools:
                        redis_client().setex(key, 300, json.dumps(result))
                except (RedisError, HTTPException):
                    pass
                return {
                    **result,
                    "usage": usage or None,
                    "estimated_cost_usd": cost,
                    "attempts": attempts,
                    "cached": False,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                }
    finally:
        if own_client:
            client.close()
    raise GatewayUnavailable("Configured model providers are unavailable")
