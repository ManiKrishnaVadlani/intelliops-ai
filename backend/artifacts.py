import io
import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit


def location(workspace, job_id):
    name = f"{workspace.hex}/{job_id}.joblib"
    bucket = os.getenv("MODEL_S3_BUCKET")
    if bucket:
        return f"s3://{bucket}/{name}"
    return str(Path(os.getenv("MODEL_ARTIFACT_DIR", "model_artifacts")) / name)


@lru_cache(maxsize=1)
def s3_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=os.getenv("MODEL_S3_ENDPOINT_URL"),
        config=Config(
            connect_timeout=3,
            read_timeout=10,
            retries={"max_attempts": 2},
            s3={"addressing_style": "path"},
        ),
    )


def publish(artifact, payload):
    import joblib

    if artifact.startswith("s3://"):
        url = urlsplit(artifact)
        with io.BytesIO() as buffer:
            joblib.dump(payload, buffer, compress=3)
            buffer.seek(0)
            s3_client().upload_fileobj(buffer, url.netloc, url.path.lstrip("/"))
        return

    path = Path(artifact)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    joblib.dump(payload, temporary)
    temporary.replace(path)


def load(artifact):
    import joblib

    if artifact.startswith("s3://"):
        url = urlsplit(artifact)
        with io.BytesIO() as buffer:
            s3_client().download_fileobj(url.netloc, url.path.lstrip("/"), buffer)
            buffer.seek(0)
            return joblib.load(buffer)
    return joblib.load(artifact)
