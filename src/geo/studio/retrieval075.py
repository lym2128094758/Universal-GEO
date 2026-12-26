"""Evaluate a saved run against immutable local competitor revisions."""

from contextlib import contextmanager
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from geo.experiments.paired_retrieval075 import comparison_pools, paired

TextID = Annotated[str, Field(min_length=1, max_length=256)]
Revision = Annotated[StrictInt, Field(ge=1)]


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid")
    space: TextID
    name: TextID
    execution_id: TextID
    round: Annotated[StrictInt, Field(ge=0, le=32)]
    query: TextID
    competitors: Annotated[dict[TextID, Revision], Field(min_length=1, max_length=12)]
    required: Annotated[
        list[Annotated[str, Field(min_length=1, max_length=1000)]],
        Field(min_length=1, max_length=20),
    ]
    dense: StrictBool = False


@contextmanager
def vector_index(store, corpus):
    from geo.experiments.local_pilot_retrieval import LocalIndex
    from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
    from geo.studio.models8 import BGE, PINS, REVISION, _verify

    deadline = monotonic() + 25
    for file, expected in PINS.items():
        _verify(BGE / file, expected, deadline, None)
    provider = LocalOnnxEmbedding(
        BGE / "model_quantized.onnx",
        BGE / "tokenizer.json",
        provider_version=REVISION,
        batch_size=4,
    )
    try:
        with store.engine.begin() as connection:
            yield LocalIndex(connection, provider, corpus, storage="vector")
    finally:
        provider.close()


def install(app, store):
    dense_guard = Lock()

    def run_record(space, name, execution):
        entries = store.read(space, "flow_run", execution)
        if not entries or entries[0]["body"]["name"] != name:
            raise PermissionError()
        return entries[0]["body"]

    @app.post("/api/flow/retrieval-study")
    def study(request: Study):
        record = run_record(request.space, request.name, request.execution_id)
        if (
            request.query not in record["queries"]
            or request.name in request.competitors
        ):
            raise ValueError("请选择该运行中的查询和其他文章作为对照")
        if request.round > len(record["rounds"]):
            raise ValueError("不存在该轮")
        step = record["rounds"][request.round - 1] if request.round else None
        if step and step["verdict"] != "PASS":
            raise PermissionError()
        before = record["original"]
        after = step["text"] if step else before
        competitors = {}
        for name, rev in sorted(request.competitors.items()):
            rows = store.rows(
                """SELECT body->>'text' AS content FROM geo_studio.records
                WHERE space=:space AND kind='article' AND name=:name AND revision=:rev""",
                space=request.space,
                name=name,
                rev=rev,
            )
            if not rows:
                raise PermissionError()
            competitors[name] = rows[0]["content"]
        if request.dense:
            pools = comparison_pools(before, after, competitors)
            corpus = {request.query} | {
                text for pool in pools for text in pool.values()
            }
            if not dense_guard.acquire(blocking=False):
                raise HTTPException(409, "已有向量检索对照正在运行")
            try:
                with vector_index(store, corpus) as index:
                    metrics = paired(
                        before,
                        after,
                        request.query,
                        competitors,
                        request.required,
                        index=index,
                    )
            except TimeoutError as exc:
                raise HTTPException(408, "本机权重校验超时") from exc
            finally:
                dense_guard.release()
        else:
            metrics = paired(
                before, after, request.query, competitors, request.required
            )
        identity = str(uuid4())
        row = {
            **metrics,
            "study_id": identity,
            "round": request.round,
            "execution_id": request.execution_id,
            "source_revision": record["revision"],
            "verification": step["verdict"] if step else "PRESERVE",
            "competitor_revisions": request.competitors,
        }
        store.save(request.space, "retrieval_study", identity, row)
        return row

    @app.get("/api/flow/retrieval-study")
    def read_study(space: str, name: str, execution_id: str, study_id: str = ""):
        run_record(space, name, execution_id)
        if not study_id:
            return store.rows(
                """SELECT name AS study_id, body->'round' AS round,
                          body->>'query' AS query, body->'delta_context_budget' AS delta_context_budget
                   FROM geo_studio.records
                   WHERE space=:space AND kind='retrieval_study' AND body->>'execution_id'=:execution
                   ORDER BY created DESC, name DESC LIMIT 12""",
                space=space,
                execution=execution_id,
            )
        rows = store.read(space, "retrieval_study", study_id)
        if not rows or rows[0]["body"]["execution_id"] != execution_id:
            raise PermissionError()
        return rows[0]["body"]
