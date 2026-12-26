from hashlib import sha256
from io import BytesIO

from geo.studio.objects27 import _matches_bytes


class ShortReader(BytesIO):
    def readinto(self, view):
        return super().readinto(view[:23])


def test_bounded_hash_accepts_short_chunks_and_identical_bytes():
    data = b"fixture" * 111
    assert _matches_bytes(ShortReader(data), len(data), sha256(data).hexdigest())


def test_bounded_hash_rejects_truncated_extended_or_altered_objects():
    data = b"fixture" * 111
    key = sha256(data).hexdigest()
    for changed in (data[:-1], data + b"X", b"!" + data[1:]):
        assert not _matches_bytes(BytesIO(changed), len(data), key)
