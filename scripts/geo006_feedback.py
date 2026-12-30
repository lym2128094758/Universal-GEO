"""Stream one record at a time. Public tables store only foreign keys and counts."""

from collections import defaultdict

from geo.experiments.geo006_feedback import Observation, Offer
from scripts.geo001_recount import OUT, require, rows, write
from scripts.geo006_audit import EXT, R2
from scripts.geo006_recheck import run
from scripts.run_geo001_round1 import save


def project():
    table = run()
    original = {(r["family"], r["ordinal"]): r for r in rows(OUT / "pool.csv")}
    outcomes = {(r["family"], r["arm_id"]): r for r in rows(R2 / "outcomes.csv")}
    pools = defaultdict(list)
    for r in table:
        k = r["family"]
        src = original[k, r["ordinal"]]
        pools[k].append((r, src))
    pairs = {(x["family"], x["ordinal"]): x for x in rows(R2 / "paired.csv")}
    for x in rows(R2 / "rechecked.csv"):
        k = x["family"]
        arm = x["arm_id"]
        prior = outcomes[k, arm]
        require(prior["body_id"] == x["body_id"], "rejoin needed after change")
        acts = []
        for r, src in pools[k]:
            ok = (
                r["method"] == "ORIGINAL"
                or r["role"] == "STRATEGY"
                and r["prior" if arm in "AB" else "shadow"] == "1"
            )
            gate = "PENDING_REVIEW" if ok and r["role"] == "STRATEGY" else src["gate"]
            acts.append(
                Offer(
                    ordinal=int(r["ordinal"]),
                    operation=r["method"],
                    version="geo001-shadow-1",
                    body_ref=None if r["body_id"] == "UNKNOWN" else r["body_id"],
                    eligible=ok,
                    verification=gate,
                    generated=src["generated"] == "SUCCESS",
                    cost=int(r["cost"]),
                )
            )
        changed = x["changed"] == "1"
        answer = pairs.get((k, x["ordinal"]))
        baseline = next(
            (
                r["strict"]
                for (f, _), r in pairs.items()
                if f == k and r["method"] == "ORIGINAL"
            ),
            None,
        )

        def flag(v):
            require(v in ("0", "1", "UNKNOWN", None), "endpoint")
            return v == "1" if v in ("0", "1") else None

        observed = prior["strict"] != "UNKNOWN"
        yield Observation(
            family=k,
            article_version=k + "/original-1",
            query_cluster=k + "/visible-1",
            question_ref=k + "/3",
            arm=arm,
            environment="GE-02/Qwen25-1.5B/answer-1",
            pool_ref=k + "/guarded",
            offers=tuple(acts),
            chosen=int(x["ordinal"]),
            decision_reason=x["reason"],
            execution="REPLAYED" if changed else "IDENTITY",
            answer_ref=(
                k + "/paired/" + x["ordinal"] if changed else k + "/original/preview"
            )
            if observed
            else None,
            answer_match=flag(prior["answer_match"]),
            strict=flag(prior["strict"]),
            baseline_strict=flag(baseline if changed else prior["strict"]),
            adjudication_ref=None,
            tokens=int(answer["new_tokens"])
            if answer and answer["new_tokens"].isdigit()
            else None,
            available=None,
            decided=None,
            settled=None,
            valid_until=None,
        )


if __name__ == "__main__":
    save(EXT / "feedback.schema.json", Observation.model_json_schema())
    write(
        EXT / "feedback.csv",
        [
            {
                "family": o.family,
                "arm": o.arm,
                "pool_ref": o.pool_ref,
                "ordinal": o.chosen,
                "execution": o.execution,
                "answer_ref": o.answer_ref or "UNKNOWN",
                "adjudication": "UNKNOWN",
                "training": "NOT_RUN",
            }
            for o in project()
        ],
    )
