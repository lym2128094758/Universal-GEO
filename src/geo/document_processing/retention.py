"""P0 manifests and byte-level integrity checks."""

from datetime import UTC
from hashlib import sha256
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field

from geo.application.content_models import InputFormat
from geo.infrastructure.storage.object_store import ObjectInfo, ObjectKey, StorageError

CONTENT_TYPES = {"text": "text/plain", "markdown": "text/markdown", "html": "text/html"}


class P0Record(BaseModel):
    tenant_id: UUID
    source_article_id: UUID
    article_version_id: UUID
    root_family_id: UUID
    version_num: Annotated[int, Field(ge=1)]
    input_format: InputFormat
    object_kind: Literal["raw", "snapshot"]
    object_name: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,127}$")]
    content_type: Annotated[str, Field(min_length=1)]
    content_sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    raw_object_uri: Annotated[str, Field(min_length=1)]
    raw_content_length: Annotated[int, Field(gt=0)]
    created_at: AwareDatetime
    object_version: Annotated[str, Field(min_length=1)]

    def object_key(self) -> ObjectKey:
        return ObjectKey(self.tenant_id, self.root_family_id, self.object_name)

    def verify(self, info: ObjectInfo, data: bytes) -> None:
        info.verify(data)
        if (
            self.raw_object_uri != info.uri
            or self.raw_content_length != info.length
            or self.content_sha256 != info.sha256
            or self.content_sha256 != sha256(data).hexdigest()
            or self.content_type != info.content_type
            or self.object_version != info.version
            or self.created_at != info.created_at.astimezone(UTC)
        ):
            raise StorageError("P0 manifest differs from the stored object.")


class PageSnapshot(BaseModel):
    raw_html: str = Field(min_length=1, max_length=1_048_576)
    dom_snapshot: str | None = Field(default=None, max_length=1_048_576)
    ax_snapshot: str | None = Field(default=None, max_length=1_048_576)
    captured_at: AwareDatetime
    source_uri: str = Field(min_length=1, max_length=4096)


class SnapshotReceipt(P0Record):
    snapshot_sha256: str
    captured_at: AwareDatetime
    source_uri: str
