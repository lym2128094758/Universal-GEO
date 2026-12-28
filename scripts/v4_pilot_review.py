"""Verify five complete, blinded cases before allowing expansion."""

import sys
from pathlib import Path

from geo.studio.engine_v4_review import prompts
from scripts.v4_machine_review import digest, put, read, schedule


def verify(base, out):
    docs, jobs = schedule(base, out)
    ids = set()
    for job in jobs[:5]:
        r = read(out / "machine" / (job["job"] + ".json"))
        x = docs[job["i"]]
        t = x["source"]
        v = x["b"] if x["a"] == t else x["a"]
        assert r["job"] == job and r["binding"] == digest([t, v, x["questions"]])
        assert r["machine_only"] and not r["authorized_for_save"] and not r["approval"]
        assert len(r["dimensions"]) == 18 and set(r["roles"]) == set("ABCDE")
        assert r["nli_cost"]["pairs"] > 0 and r["roles"]["B"]["verdicts"]
        for role, key in zip("AC", r["requests"], strict=True):
            a = read(out / "cache" / (key + ".json"))
            assert a["prompt"] == prompts(t, v, x["questions"], job["flip"])[role][0]
            assert a["role"] == role and a["usage"]["completion_tokens"] > 0
            assert ("授权依据" in a["prompt"]) == (role == "A")
            assert a["answer"]["pick"] == r["roles"][role]["pick"]
            ids.add(key)
    assert len(ids) == 10
    put(
        out / "pilot-proof.json",
        {
            "valid": 5,
            "distinct_requests": 10,
            "approval": False,
            "machine_only": True,
            "dimensions": 18,
            "blind_payloads_verified": True,
        },
    )


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
