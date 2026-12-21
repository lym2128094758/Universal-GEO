"""Load the versioned 9B-3 manifest and refuse changes under the same digest."""

import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

PATH = Path(__file__).resolve().parents[3] / "configs" / "feature_manifest_v1.json"
# Public content checksum for the immutable feature definition.
V1_SHA256 = "4d48db0412991891d7fb65f0d828e150daae649a1c396f25abe110cdaf63bd16"  # pragma: allowlist secret


@lru_cache(maxsize=1)
def manifest() -> dict:
    data = json.loads(PATH.read_text(encoding="utf-8"))
    claimed = data.pop("content_sha256")
    encoded = json.dumps(
        data, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode()
    if claimed != V1_SHA256 or claimed != sha256(encoded).hexdigest():
        raise ValueError("Feature manifest digest mismatch.")
    ids = [item["feature_id"] for item in data["features"]]
    expected = [
        *(f"F_ART_{index:02}" for index in range(1, 17)),
        "F_QRY_01",
        "F_QRY_02",
        "F_AX_01",
        "F_EV_DIR",
    ]
    if ids != expected:
        raise ValueError("Invalid version 1 feature order.")
    return data | {"content_sha256": claimed}
