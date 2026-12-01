import os
from functools import lru_cache

from fastapi import HTTPException, Request
from redis import Redis
from redis.exceptions import RedisError


@lru_cache(maxsize=1)
def redis_client():
    url = os.getenv("REDIS_URL")
    if not url:
        raise HTTPException(503, "Rate limiter is unconfigured")
    return Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)


def limit_auth(request: Request):
    address = request.client.host if request.client else "unknown"
    limit_bucket("auth:" + address, 15)


def limit_bucket(bucket, maximum, seconds=60):
    key = "intelliops:rate:" + bucket
    try:
        count = redis_client().eval(
            "local n=redis.call('INCR',KEYS[1]); "
            "if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]) end; return n",
            1,
            key,
            seconds,
        )
    except RedisError as error:
        raise HTTPException(503, "Rate limiter unavailable") from error
    if count > maximum:
        raise HTTPException(
            429, "Too many requests", headers={"Retry-After": str(seconds)}
        )


def limit_deployment(feature):
    setting = os.getenv("INTELLIOPS_" + feature.upper() + "_DAILY_LIMIT")
    if os.getenv("INTELLIOPS_PROFILE") == "free":
        setting = setting or "0"
    if setting is None or setting == "":
        return
    try:
        budget = int(setting)
    except ValueError as error:
        raise HTTPException(503, "Deployment budget is misconfigured") from error
    if budget < 0:
        raise HTTPException(503, "Deployment budget is misconfigured")
    if budget == 0:
        raise HTTPException(403, "This operation is disabled")
    limit_bucket("deployment:" + feature, budget, 86400)
