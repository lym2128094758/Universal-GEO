"""Local account-owner confirmation for one fixed InkStone probe."""

import argparse
import json
import os
import sys
import unicodedata
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from geo.application.article_import import prepare_article
from geo.application.content_errors import ContentError
from geo.application.content_models import ArticleImport, ProjectFields
from geo.application.material_facts import MaterialInput, register_material
from geo.infrastructure.db.repos import article_repo, project_repo
from geo.infrastructure.db.session import create_db_engine
from geo.infrastructure.llm.adapter import Capabilities, Model, ModelError
from geo.infrastructure.llm.authorization import request_fingerprint
from geo.infrastructure.llm.budget import BudgetLedger, tenant_connection
from geo.infrastructure.llm.inkstone import BASE_URL, PROVIDER, local_config
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from geo.infrastructure.storage.local_store import LocalStore
from scripts.geo_model_001b_probe import (
    INPUT_BOUND,
    MODEL,
    OUTPUT_BOUND,
    PRICE,
    PROMPT,
    make_request,
    run,
)

DATABASE = "geo_test_model_001b"
TENANT = uuid5(NAMESPACE_URL, "UniversalGEO/GEO-MODEL-001-B/isolation")
PROJECT_NAME = "GEO-MODEL-001-B isolated probe"
MODEL_ROW = f"{PROVIDER}:{MODEL}"
PRICE_VERSION = "geo-model-001b-1000-4000"
MODEL_CONFIG = Model(
    provider=PROVIDER,
    name=MODEL,
    catalogue_id=MODEL_ROW,
    external=True,
    config_version="geo-model-001b-probe-r1",
    capabilities=Capabilities(
        max_context=INPUT_BOUND, max_output=OUTPUT_BOUND, concurrency=1
    ),
)
ARTICLE = """青岑工坊在虚构的北溪街区开设木刻体验课。课程共120分钟，每场限8人。
报名者须年满16周岁。未满18周岁的参与者须由监护人现场签署安全须知。

北溪门店普通场每人140元。课程开始至少24小时前取消可全额退款。临时加场另行公布规则。
教师先示范刀具握法，再指导描线、试刻和印样。课程包含一块练习木版，不包含进阶套色指导。"""


def prepare(engine: Engine, root: Path) -> tuple[UUID, UUID]:
    with engine.begin() as db:
        db.execute(text("SELECT pg_advisory_xact_lock(301001)"))
        db.exec_driver_sql(
            "INSERT INTO geo_core.tenants(tenant_id,tenant_name) VALUES (%s,%s) "
            "ON CONFLICT (tenant_id) DO NOTHING",
            (TENANT, PROJECT_NAME),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_models(llm_model_id,provider_name,snapshot_version) "
            "VALUES (%s,%s,'alias') ON CONFLICT DO NOTHING",
            (MODEL_ROW, PROVIDER),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_prices VALUES "
            "(%s,%s,1000,1000,4000,now(),NULL,false,'INK_POINT') ON CONFLICT DO NOTHING",
            (MODEL_ROW, PRICE_VERSION),
        )
        db.exec_driver_sql(
            "INSERT INTO geo_core.llm_budget_limits VALUES "
            "(%s,false,NULL,NULL,NULL,'INK_POINT',100,100,100) ON CONFLICT DO NOTHING",
            (TENANT,),
        )
        db.exec_driver_sql("SET LOCAL ROLE role_prod_app")
        db.exec_driver_sql(
            "SELECT set_config('geo.tenant_id',%s,true),"
            "set_config('app.current_tenant_id',%s,true)",
            (str(TENANT), str(TENANT)),
        )
        project = db.exec_driver_sql(
            "SELECT portfolio_id FROM geo_core.content_portfolios WHERE portfolio_name=%s",
            (PROJECT_NAME,),
        ).scalar_one_or_none()
        if project is None:
            project = project_repo.create_project(
                db, TENANT, ProjectFields(name=PROJECT_NAME)
            ).project_id
        existing_material = db.exec_driver_sql(
            "SELECT material_id FROM geo_core.client_materials "
            "WHERE project_id=%s AND origin_ref=%s",
            (project, "GEO-MODEL-001-B synthetic only"),
        ).scalar_one_or_none()
        if existing_material is not None:
            return project, existing_material
        store = LocalStore(root / "r1-objects", TENANT)
        source = article_repo.import_article(
            db,
            TENANT,
            prepare_article(
                ArticleImport(
                    project_id=project,
                    title="虚构木刻体验课",
                    input_format="text",
                    content=ARTICLE,
                )
            ),
            store,
        ).article
        material = register_material(
            db,
            store,
            "synthetic-fixture-bootstrap",
            MaterialInput(
                project_id=project,
                article_version_id=source.version_id,
                zone_type="opinion",
                corpus_zone="research",
                source_tier="D",
                origin_ref="GEO-MODEL-001-B synthetic only",
                tier_basis="synthetic",
            ),
        )["material_id"]
        return project, material


def audit(engine: Engine, trace: UUID, action: str, fingerprint: str) -> None:
    with tenant_connection(engine, TENANT) as db:
        db.exec_driver_sql(
            "INSERT INTO geo_core.audit_logs(log_id,trace_id,tenant_id,actor_id,action_type,target_entity,detail_jsonb) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s::jsonb) ON CONFLICT DO NOTHING",
            (
                uuid5(trace, action),
                trace,
                TENANT,
                "local-account-operator"
                if action.endswith("CONFIRMED")
                else "probe-launcher",
                action,
                "GEO-MODEL-001-B",
                json.dumps(
                    {
                        "request_sha256": fingerprint,
                        "stage": "CONNECTION_ONLY",
                        "model": MODEL,
                        "max_tokens": OUTPUT_BOUND,
                        "reserved_ink_points": "2.304",
                    }
                ),
            ),
        )


def probe_request(engine: Engine, project: UUID, material: UUID):
    request = make_request(project, material).model_copy(update={"material_ids": ()})
    fingerprint = request_fingerprint(request, MODEL_CONFIG, None)
    request = request.model_copy(update={"trace_id": uuid5(TENANT, fingerprint)})
    audit(engine, request.trace_id, "MODEL_PROBE_APPROVAL_REQUESTED", fingerprint)
    return request, fingerprint


def probe(engine: Engine, root: Path, project: UUID, material: UUID) -> int:
    if (root / "reservation.json").exists() or (root / "receipt.json").exists():
        raise ModelError("ERR_PROBE_ALREADY_RESERVED")
    request, fingerprint = probe_request(engine, project, material)
    print(f"阶段 1 · {BASE_URL} · {MODEL}\n唯一外发文本：{PROMPT}", flush=True)
    print("最多一次请求，最多 2.304 墨点。以下确认只授权探针，业务材料仍待独立审批。")
    print(
        "请从账户官方说明确认：1214 接受 max_tokens=64，且该上限包含全部计费输出及推理 Token；输入/输出按 1000/4000 墨点每百万 Token 计费。"
    )
    if (
        input("仅在已确认上述限制及同意外发时输入 CONFIRM-1214：").strip()
        != "CONFIRM-1214"
    ):
        return 2
    base, name, credential = local_config()
    if not credential or name != MODEL:
        raise ModelError("ERR_PROBE_CREDENTIAL_OR_MODEL_MISSING")
    audit(engine, request.trace_id, "MODEL_PROBE_OWNER_CONFIRMED", fingerprint)
    adapter = OpenAICompatible(
        MODEL_CONFIG, base, credential, require_reported_model=True
    )
    ledger = BudgetLedger(engine)
    body = None

    def dispatch():
        nonlocal body
        with tenant_connection(engine, TENANT) as db:
            if db.exec_driver_sql(
                "SELECT EXISTS (SELECT 1 FROM geo_core.cost_ledger WHERE NOT is_mock)"
            ).scalar_one():
                raise ModelError("ERR_PROBE_LEDGER_NOT_EMPTY")
        reservation = ledger.reserve(TENANT, request, MODEL_CONFIG)
        if reservation.price != PRICE:
            ledger.settle(TENANT, reservation, None, "PRICE_MISMATCH")
            raise ModelError("ERR_PROBE_PRICE_UNCONFIRMED")
        try:
            response = adapter.generate(request, None, timeout=30)
            body = "".join(
                char
                for char in response.text.replace(credential, "[REDACTED]")
                if not unicodedata.category(char).startswith("C")
            )
            return response.model_copy(update={"ledger_call_id": reservation.call_id})
        finally:
            ledger.settle(
                TENANT,
                reservation,
                None,
                "CONSOLE_RECONCILIATION_REQUIRED",
                ambiguous=True,
            )

    receipt = run(root, adapter, request, dispatch=dispatch)
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    if body is not None:
        print(f"真实响应正文：{body}")
    print(f"本地回执：{root / 'receipt.json'}。需要控制台对账；阶段 2 仍关闭。")
    return 0 if receipt["status"] == "PENDING_CONSOLE_RECONCILIATION" else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "probe"))
    args = parser.parse_args()
    try:
        root = Path(os.environ["LOCALAPPDATA"]) / "UniversalGEO" / "GEO-MODEL-001-B"
        url = make_url(os.environ["GEO_DATABASE_URL"])
        if url.host != "127.0.0.1" or url.database != DATABASE or url.query:
            raise ModelError("ERR_PROBE_ISOLATION_UNCONFIRMED")
        engine = create_db_engine(url)
        try:
            command.upgrade(Config("alembic.ini"), "head")
            project, material = prepare(engine, root)
            if args.mode == "prepare":
                probe_request(engine, project, material)
                ready = not any(
                    (root / name).exists()
                    for name in ("reservation.json", "receipt.json")
                )
                print(
                    f"隔离库、虚构材料、模型和预算已准备。首调可申请：{ready}。阶段 2 待独立审批。"
                )
                return 0 if ready else 2
            return probe(engine, root, project, material)
        finally:
            engine.dispose()
    except (
        ContentError,
        EOFError,
        KeyError,
        OSError,
        ValueError,
        ModelError,
        SQLAlchemyError,
    ) as error:
        print(
            error.code
            if isinstance(error, ModelError)
            else "ERR_GEO_MODEL_TEST_LOCAL_SETUP",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
