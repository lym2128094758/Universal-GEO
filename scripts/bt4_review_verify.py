"""Cross-check the review counts against the anonymous BT004 ledgers."""

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research/review/core-breakthrough004"


def rows(name):
    with (ROOT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def keyed(name, *columns):
    data = rows(name)
    index = {tuple(r[k] for k in columns): r for r in data}
    assert len(index) == len(data)
    return index


def verify():
    w = keyed("witness", "id", "q")
    q = keyed("questions", "id", "q")
    assert w.keys() == {k for k, x in q.items() if x["group"] == "dev48"}
    for k, x in w.items():
        assert x["human"] == "False" and x["proof"] == q[k]["full"]
        assert (x["potential_undercoverage"] == "True") == (
            x["judgment"] == "SOURCE_WITNESS" and x["proof"] == "False"
        )
    actions = keyed("actions", "id")
    families = keyed("edit-families", "ordinal")
    assert len(actions) == len(families) == 200
    for (k,), x in actions.items():
        f = families[str(int(k[1:])),]
        counts = [
            int(x[n])
            for n in ("move", "extract", "compress", "direct_answer", "source_bind")
        ]
        assert sum(counts) == int(f["proposals"])
        n = sum(c > 0 for c in counts)
        assert n == int(f["attempted_mechanisms"]) == int(x["distinct_labels"])
        assert int(x["distinct_actions"]) == n - int(min(counts[:2]) > 0)
    words = keyed("wording", "id", "arm")
    jobs = keyed("rewrite", "id", "arm")
    assert words.keys() == jobs.keys() and len(words) == 180
    for k, x in words.items():
        assert (x["changed"] == "True") == (jobs[k]["status"] == "CHANGED")
        assert x["approved"] == jobs[k]["approved"] == "False"
        assert x["lexical"] == "False" or x["changed"] == "True"
    report = (ROOT / "answers.md").read_text(encoding="utf8")
    assert list(map(int, re.findall(r"^(\d+)\. ", report, re.MULTILINE))) == list(
        range(1, 41)
    )
    for link in re.findall(r"\]\(([^)]+)\)", report):
        assert (ROOT / link).is_file(), link
    return {
        "questions": len(w),
        "witnesses": sum(x["judgment"] == "SOURCE_WITNESS" for x in w.values()),
        "possible_misses": sum(
            x["potential_undercoverage"] == "True" for x in w.values()
        ),
        "distinct_actions_multiple": sum(
            int(x["distinct_actions"]) > 1 for x in actions.values()
        ),
        "distinct_labels_multiple": sum(
            int(x["distinct_labels"]) > 1 for x in actions.values()
        ),
        "lexical_outputs": sum(x["lexical"] == "True" for x in words.values()),
        "lexical_articles": len(
            {k for (k, _), x in words.items() if x["lexical"] == "True"}
        ),
    }


if __name__ == "__main__":
    actual = verify()
    assert (
        actual
        == json.loads((ROOT / "acceptance.json").read_text(encoding="utf8"))[
            "supplement"
        ]
    )
    print(json.dumps(actual, indent=2))
