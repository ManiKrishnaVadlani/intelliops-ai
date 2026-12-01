from rq import Worker

from backend.rate_limit import redis_client

if __name__ == "__main__":
    Worker(["models"], connection=redis_client()).work()
