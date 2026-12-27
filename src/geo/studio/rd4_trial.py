"""Read-only multi-query comparison for a saved Studio article."""

from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_verify.nli import OfflineNLI
from geo.studio import models8
from geo.studio.rd3_evidence import pairs
from geo.studio.rd4_generation import infer
from geo.studio.rd4_interventions import NAMES, arms
from geo.studio.rd4_workbench import experiment


def local(job, t):
    deadline = monotonic() + 300
    cancel = Event()
    path = Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb"
    pins = {
        "model.onnx": "18307c3bcb5d896a624c077af061b259d341829f3d13c8b3d49a044e28d4fe6a",  # pragma: allowlist secret - verified public NLI file SHA256
        "tokenizer.json": "e23095eb61ba944c7be3a5d3e8ec19e37ce7ced0daa03550bde03e83c21b3f8a",  # pragma: allowlist secret - verified public NLI file SHA256
        "config.json": "bc7b85f164a17c1b007d87fb99d3676f4a4d2e6511d2288dd3f5334dc0f34e6b",  # pragma: allowlist secret - verified public NLI file SHA256
    }
    with models8.service._lease(deadline, cancel):
        models8.service._release()
        for f, h in pins.items():
            models8._verify(path / f, h, deadline, cancel)
        verifier = OfflineNLI(path)
        with models8._local_chat_session(deadline, cancel, context_size=4096) as (
            client,
            backend,
        ):

            def call(kind, prompt, limit):
                return {**infer(client, kind, prompt, limit), "backend": dict(backend)}

            return experiment(t, job, call, verifier)


def estimate(text, queries):
    # A transparent first-window diagnostic, not a retrieval or answer score.
    window = pairs(text[:450])
    return [round(len(window & pairs(q)) / max(1, len(pairs(q))), 4) for q in queries]


def preview(source, qs, paused, generate=False):
    t = source["text"]
    if len(qs) < 2 or len(t) > 60000:
        raise ValueError("需要两个不同问题，文章上限六万字")
    job, edits = arms(t, qs, source["format"], source["frozen"])
    status = "NO_SLOT" if not job["choices"] else "READY"
    if job["strategy"] in paused:
        status = "PAUSED"
    if source["frozen"]:
        status = "FROZEN"
    proposals = []
    base = estimate(t, qs)

    def append(k, title, v):
        text = v.get("text", t)
        after = estimate(text, qs)
        proposals.append(
            {
                "id": k,
                "name": title,
                "text": text,
                "patch": v.get("patch"),
                "status": v["status"],
                "review": v.get("review", v.get("codes", {})),
                "risks": v.get("locks", []),
                "delta": [round(y - x, 4) for x, y in zip(base, after, strict=True)],
                "changed": text != t,
                "authorized_for_save": False,
            }
        )

    run = None
    if status == "READY":
        for k in ("E06", "E09", "E16", "E18"):
            append(k, NAMES[int(k[1:])], edits[k])
        if generate:
            run = local(job, t)
            status = run["status"]
            for k, v in run["drafts"].items():
                append(k, "本机模型局部改写", v)
    return {
        "mode": "RESEARCH_ONLY",
        "diagnosis": job,
        "status": status,
        "proposals": proposals,
        "run": run,
        "retained": t,
        "baseline": base,
        "decision": "NO_OP",
        "reason": "窗口内字面覆盖不能证明答案正确。模型改写需另行复核。",
        "authorized_for_save": False,
    }
