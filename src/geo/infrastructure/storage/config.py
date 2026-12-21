"""Select a storage backend without exposing credentials to requests."""

import os
from pathlib import Path
from uuid import UUID

from geo.infrastructure.storage.cos_store import CosStore
from geo.infrastructure.storage.local_store import LocalStore
from geo.infrastructure.storage.object_store import ObjectStore, StorageError


def open_store(tenant_id: UUID) -> ObjectStore:
    backend = os.getenv("GEO_OBJECT_STORE", "local")
    if backend == "local":
        return LocalStore(Path(os.getenv("GEO_OBJECT_ROOT", "data/objects")), tenant_id)
    if backend not in {"s3", "cos"}:
        raise StorageError("Unknown object storage backend.")
    try:
        import boto3

        bucket = os.environ["GEO_S3_BUCKET"]
        endpoint = (
            os.environ["GEO_S3_ENDPOINT"]
            if backend == "cos"
            else os.getenv("GEO_S3_ENDPOINT")
        )
        client = boto3.client("s3", endpoint_url=endpoint)
    except Exception as exc:
        raise StorageError("S3 storage could not be configured.") from exc
    return CosStore(client, bucket, tenant_id, tencent=backend == "cos")
