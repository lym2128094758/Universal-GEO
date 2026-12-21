"""S3-compatible backend. The injected client must support conditional writes."""

from hashlib import sha256
from typing import Any
from uuid import UUID

from geo.infrastructure.storage.object_store import (
    ObjectInfo,
    ObjectKey,
    StorageError,
    require_scope,
)


def _status(exc: Exception) -> int | None:
    return (
        getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
    )


class CosStore:
    def __init__(
        self, client: Any, bucket: str, tenant_id: UUID, *, tencent: bool = False
    ) -> None:
        self.client = client
        self.bucket = bucket
        self.tenant_id = tenant_id
        self.tencent = tencent
        if tencent:
            client.meta.events.register("before-sign.s3.PutObject", _cos_no_overwrite)

    def _location(self, key: ObjectKey) -> dict[str, str]:
        require_scope(self.tenant_id, key)
        return {"Bucket": self.bucket, "Key": key.path}

    def _info(self, key: ObjectKey, response: dict) -> ObjectInfo:
        try:
            digest = response["Metadata"]["sha256"]
            return ObjectInfo(
                f"s3://{self.bucket}/{key.path}",
                response["ContentLength"],
                digest,
                response["ContentType"],
                response["LastModified"],
                response.get("VersionId") or digest,
            )
        except KeyError as exc:
            raise StorageError("Object metadata incomplete.") from exc

    def put_bytes(self, key: ObjectKey, data: bytes, content_type: str) -> ObjectInfo:
        location = self._location(key)
        digest = sha256(data).hexdigest()
        try:
            if self.tencent and self.client.get_bucket_versioning(
                Bucket=self.bucket
            ).get("Status"):
                raise StorageError(
                    "COS conditional uploads require a never-versioned bucket."
                )
            self.client.put_object(
                **location,
                Body=data,
                ContentType=content_type,
                Metadata={"sha256": digest},
                **({} if self.tencent else {"IfNoneMatch": "*"}),
            )
        except Exception as exc:
            code = getattr(exc, "response", {}).get("Error", {}).get("Code")
            conflict = (
                (_status(exc) == 409 and code == "FileAlreadyExists")
                if self.tencent
                else _status(exc) == 412
            )
            if not conflict:
                raise StorageError("Conditional object upload failed.") from exc
        info = self.head(key)
        if (
            info.sha256 != digest
            or info.content_type != content_type
            or self.get_bytes(key) != data
        ):
            raise StorageError("Immutable object already contains different data.")
        return info

    def get_bytes(self, key: ObjectKey) -> bytes:
        location = self._location(key)
        try:
            response = self.client.get_object(**location)
            stream = response["Body"]
            try:
                data = stream.read()
            finally:
                stream.close()
            self._info(key, response).verify(data)
        except Exception as exc:
            raise StorageError("Object download or verification failed.") from exc
        return data

    def head(self, key: ObjectKey) -> ObjectInfo:
        location = self._location(key)
        try:
            return self._info(key, self.client.head_object(**location))
        except Exception as exc:
            raise StorageError("Object metadata unavailable.") from exc

    def exists(self, key: ObjectKey) -> bool:
        location = self._location(key)
        try:
            self._info(key, self.client.head_object(**location))
        except Exception as exc:
            if _status(exc) == 404:
                return False
            raise StorageError("Object existence could not be checked.") from exc
        return True

    def delete(self, key: ObjectKey) -> None:
        location = self._location(key)
        try:
            self.client.delete_object(**location)
        except Exception as exc:
            raise StorageError("Object deletion failed.") from exc


def _cos_no_overwrite(request: Any, **kwargs: Any) -> None:
    request.headers["x-cos-forbid-overwrite"] = "true"
