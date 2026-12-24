"""Local study console routes. The only write beyond study data is a queue request."""

from collections import Counter
from datetime import UTC, datetime
from uuid import UUID, uuid4

from geo.build_audit import DEFAULT, rows
from geo.build_audit.ledger import reconcile
from geo.build_learning.warehouse import checksum
from geo.studio.lab2_design import (
    DESIGNS,
    METRICS,
    MODELS,
    SPLITS,
    Study,
    execute_study,
    freeze,
)
from geo.studio.lab2_learning import feedback, run_learning, simulate
from geo.studio.service import OUT


def dispatch2(store, job, pulse):
    if job["kind"] == "lab2_experiment":
        return execute_study(store, job, pulse)
    if job["kind"] == "lab2_train":
        return run_learning(store, job, pulse)
    raise ValueError("未知科研任务")


def archive():
    path = OUT / "01_历史审计/replay.csv"
    if not path.exists():
        return []
    return [
        {
            k: r[k]
            for k in (
                "family",
                "query",
                "arm",
                "trace",
                "recheck",
                "operations",
                "estimated_ink",
            )
        }
        for r in rows(path)
    ]


def raw_output(trace):
    index = {r["trace"]: r for r in archive()}
    if trace not in index:
        raise ValueError("未归档的执行")
    entries, replay = reconcile(DEFAULT)
    record = index[trace]
    matches = [r for r in entries if r["trace"] == trace]
    if not matches or any(
        [r["family"], r["query"], r["arm"]]
        != [record[k] for k in ("family", "query", "arm")]
        for r in matches
    ):
        raise ValueError("归档归属不一致")
    responses = replay.get(trace, [])
    visible = [r for r in matches if r["response_sha256"]]
    if len(visible) != len(responses):
        raise ValueError("回执不足")
    return {
        "source": "HISTORICAL_REPLAY",
        "visible_only": True,
        "responses": [
            {
                k: r[k]
                for k in (
                    "request_sha256",
                    "response_sha256",
                    "model",
                    "operation",
                    "finish_reason",
                )
            }
            | {"output": text}
            for r, text in zip(visible, responses, strict=True)
        ],
    }


def selection(store, s, p):
    identity = str(UUID(p["job"]))
    rows_ = store.rows(
        """SELECT result,payload FROM geo_studio.jobs WHERE space=:s AND id=:id
                       AND status='done' AND kind='lab2_train'""",
        s=s,
        id=identity,
    )
    if not rows_ or not all(
        isinstance(p.get(k), str) and 0 < len(p[k].strip()) <= 300
        for k in ("actor", "reason")
    ):
        raise ValueError("请指定已完成的训练、审核人及依据")
    result = rows_[0]["result"]
    if (
        result["dataset_version"]
        != simulate(rows_[0]["payload"]["seed"], s)["dataset_version"]
    ):
        raise ValueError("合成数据无法回放")
    mode = p["action"]
    allowed = {"shadow", "rollback", "candidate_approve", "candidate_reject"}
    if mode not in allowed or result["source"] != "SYNTHETIC" or result["production"]:
        raise PermissionError()
    candidate = mode.startswith("candidate")
    if candidate and (
        not result["quarantine"]
        or any(not x["checks"]["passed"] or x["enabled"] for x in result["quarantine"])
    ):
        raise ValueError("候选或反例未通过")
    name = identity if candidate else "shadow"
    history = store.read(s, "lab2_review", name, True)
    rev = history[0]["revision"] if history else 0
    if mode == "rollback":
        past = [x for x in history[1:] if x["body"]["job"] == identity]
        if not past or identity == history[0]["body"]["job"]:
            raise ValueError("只能回退到此前选过的影子版本")
    if mode == "shadow" and history and history[0]["body"]["job"] == identity:
        raise ValueError("当前已选择该版本")
    record = {k: p[k] for k in ("actor", "reason", "action")}
    record.update(
        job=identity,
        run_id=result["shadow"]["selected"],
        production=False,
        enabled=False,
        purpose="QUARANTINE_REVIEW" if candidate else "SYNTHETIC_SHADOW",
        actor_verified=False,
    )
    if p.get("base") != rev:
        raise ValueError("复核记录已变化")
    return store.save(s, "lab2_review", name, record, base=rev)


def install(app, store):
    def check(s):
        if not s or not store.read("_", "project", s):
            raise PermissionError()

    @app.get("/api/lab2/home")
    def home(space: str):
        check(space)
        history = archive()
        reviews = store.read(space, "lab2_review", history=True)
        selected = next((r for r in reviews if r["name"] == "shadow"), None)
        result = None
        if selected:
            result = store.rows(
                """SELECT result->'shadow' AS shadow FROM geo_studio.jobs
            WHERE space=:s AND id=:i AND status='done' AND kind='lab2_train'""",
                s=space,
                i=selected["body"]["job"],
            )[0]["shadow"]
        return {
            "designs": DESIGNS,
            "metrics": METRICS,
            "models": MODELS,
            "splits": SPLITS,
            "feedback": feedback(store, space),
            "reviews": reviews,
            "shadow": result,
            "history": history,
            "historic_verdicts": dict(Counter(x["recheck"] for x in history)),
            "jobs": store.rows(
                """SELECT id,status,kind,created,attempt,error,
                payload->'config'->>'title' AS title,payload->>'seed' AS seed,
                checkpoint->'done' AS done,checkpoint->'total' AS total FROM geo_studio.jobs
                WHERE space=:s AND kind IN ('lab2_train','lab2_experiment') ORDER BY created DESC""",
                s=space,
            ),
        }

    @app.post("/api/lab2/prepare")
    def preview(p: dict):
        check(p["space"])
        return Study.model_validate(p["config"]).expand()

    @app.post("/api/lab2/quality")
    def quality_check(p: dict):
        from geo.studio.lab2_design import prepare
        from geo.studio.qc5 import quality

        check(p["space"])
        c = Study.model_validate(p["config"])
        if c.dataset == "project" and not c.authorized:
            raise PermissionError()
        exp, links = prepare(store, p["space"], c)
        return quality(exp, links)

    @app.post("/api/lab2/audit")
    def rerun_stats(p: dict):
        from geo.studio.qc5 import audit_export

        s = p["space"]
        check(s)
        records = store.rows(
            """SELECT payload,result FROM geo_studio.jobs
            WHERE space=:s AND id=:id AND kind='lab2_experiment' AND status='done'""",
            s=s,
            id=str(UUID(p["job"])),
        )
        if not records:
            raise PermissionError()
        row = records[0]
        return audit_export(
            {"registration": row["payload"], "result": row["result"]},
            space=s,
            store=store,
        )

    @app.post("/api/lab2/run")
    def run(p: dict):
        s = p["space"]
        check(s)
        payload = freeze(store, s, p["config"])
        return store.enqueue(s, "lab2_experiment", payload, "study/" + payload["id"])

    @app.post("/api/lab2/train")
    def fit(p: dict):
        s = p["space"]
        check(s)
        if type(p["seed"]) is not int or not 0 <= p["seed"] < 2**31:
            raise ValueError("随机种子须为非负整数且小于 2³¹")
        sample = feedback(store, s)
        index = archive()
        payload = {
            "feedback": sample,
            "feedback_stamp": checksum(sample),
            "seed": p["seed"],
            "created": datetime.now(UTC).isoformat(),
            "history_count": len(index),
            "history_hash": checksum(index),
            "history_usage": "DESCRIPTIVE_ONLY",
            "historic_verdicts": dict(Counter(x["recheck"] for x in index)),
        }
        return store.enqueue(s, "lab2_train", payload, "shadow/" + str(uuid4()))

    @app.post("/api/lab2/review")
    def review(p: dict):
        check(p["space"])
        return selection(store, p["space"], p)

    @app.post("/api/lab2/visible")
    def receipt(p: dict):
        check(p["space"])
        if p.get("local_only") is not True:
            raise PermissionError()
        return raw_output(p["trace"])
