"""Run Pilot001-A against a disposable local PostgreSQL database and offline weights."""

import argparse
import csv
import json
import os
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import make_url

from geo.application.content_models import ArticleView
from geo.benchmark.pilot001 import dataset, identifier
from geo.experiments.assignment import CELLS, Assignment, assign
from geo.experiments.exp_statistics import factorial, mde, paired, simulate_power
from geo.experiments.fixed_sources import Candidate, import_fixture, position_plan
from geo.experiments.pilot_retrieval import evaluate
from geo.experiments.provenance import Profile, digest
from geo.experiments.registration import Observation, Protocol, RunState
from geo.infrastructure.db.repos import research_runs as repo
from geo.infrastructure.db.repos.retention_repo import insert_record, put_record
from geo.infrastructure.db.session import create_db_engine
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.infrastructure.storage.local_store import LocalStore

STAMP = datetime(2026, 12, 23, tzinfo=UTC)
SEED = 20261222
ROOT = Path(__file__).resolve().parents[1]


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def protocol_for(data, model_version, window_start):
    targets = {f["family"]: UUID(f["family_id"]) for f in data["families"]}
    return Protocol(
        experiment_id=identifier("experiment"),
        revision=1,
        creator="pilot-offline-runner",
        hypothesis="Fixed competitor pool retrieval may respond to source presentation",
        strategy_versions={},
        executor_version="manual-research-v1",
        environment="E3",
        source="OFFLINE_LOCAL",
        allocation="within_family",
        arms=CELLS,
        families={UUID(f["family_id"]): f["sector"] for f in data["families"]},
        versions={
            UUID(f["family_id"]): {
                a: UUID(v["version_id"]) for a, v in f["versions"].items()
            }
            for f in data["families"]
        },
        query_versions={q["query_id"]: q["query_version"] for q in data["queries"]},
        query_families={q["query_id"]: targets[q["target"]] for q in data["queries"]},
        query_pool_version=digest(data["queries"]),
        platform="local_rag",
        surface_type="local_offline",
        manifest_artifact_hash=digest(data),
        model_version=model_version,
        real_model=True,
        window_start=window_start,
        window_end=window_start + timedelta(days=1),
        primary=("article/RRF/Hit@5",),
        secondary=("Recall@1", "Recall@3", "Recall@5", "MRR", "NDCG@5"),
        safeguards=("M12", "E07"),
        repeats=1,
        minimum_families=20,
        stopping_rule="Stop on synthetic fixture fact failure, missing family or unavailable assets",
        seed=SEED,
    )


def seed_articles(conn, data, tenant, project, storage):
    store = LocalStore(storage, tenant)
    for f in data["families"]:
        family = UUID(f["family_id"])
        article = ArticleView(
            source_article_id=identifier(f"{family}/article"),
            root_family_id=family,
            project_id=project,
            tenant_id=tenant,
            version_id=None,
            version_num=None,
            parent_version_id=None,
            title=f["brand"],
            summary="",
            content_sha256=f["versions"]["G00"]["hash"],
            source_type=None,
            input_format="markdown",
            created_at=STAMP,
            updated_at=STAMP,
        )
        for number, version in enumerate(f["versions"].values()):
            version_id = UUID(version["version_id"])
            record = put_record(
                store,
                article,
                version_id,
                number + 1,
                "markdown",
                version["text"].encode(),
                "text/markdown",
            )
            fields = {
                "tenant": tenant,
                "project": project,
                "article": article.source_article_id,
                "family": family,
                "title": article.title,
                "uri": record.raw_object_uri,
                "hash": record.content_sha256,
                "version": version_id,
                "number": number,
                "content": version["text"],
                "parent": version["parent_version_id"],
                "origin": "human_edited" if number else "human_original",
            }
            if number == 0:
                conn.execute(
                    text("""
                    INSERT INTO geo_core.source_articles (source_article_id,tenant_id,portfolio_id,
                        root_family_id,title,raw_body_uri,raw_html_uri,content_sha256)
                    VALUES (:article,:tenant,:project,:family,:title,:uri,:uri,:hash)
                """),
                    fields,
                )
            conn.execute(
                text("""
                INSERT INTO geo_core.article_versions (version_id,tenant_id,source_article_id,
                    parent_version_id,origin_type,version_num,content_markdown,structured_meta)
                VALUES (:version,:tenant,:article,:parent,:origin,:number,:content,
                    jsonb_build_object('content_sha256',CAST(:hash AS text),'raw_body_uri',CAST(:uri AS text),
                                       'input_format','markdown'))
            """),
                fields,
            )
            insert_record(conn, record)


def persist(conn, data, protocol, result, storage):
    tenant, project = uuid4(), uuid4()
    conn.execute(
        text(
            "INSERT INTO geo_core.tenants(tenant_id,tenant_name) VALUES (:t,'Pilot001-A')"
        ),
        {"t": tenant},
    )
    conn.execute(
        text(
            "INSERT INTO geo_core.content_portfolios(tenant_id,portfolio_id,domain,portfolio_name) VALUES (:t,:p,'research','Pilot001-A')"
        ),
        {"t": tenant, "p": project},
    )
    seed_articles(conn, data, tenant, project, storage)
    scope = repo.RunScope(tenant, project, identifier("run"))
    conn.exec_driver_sql("SET LOCAL ROLE role_prod_app")
    conn.execute(
        text(
            "SELECT set_config('geo.tenant_id',:t,true),set_config('geo.wp11_project_id',:p,true)"
        ),
        {"t": str(tenant), "p": str(project)},
    )
    repo.register(conn, scope, protocol)
    for state in (
        RunState.REGISTERED,
        RunState.PENDING_APPROVAL,
        RunState.APPROVED,
        RunState.RUNNING,
    ):
        repo.transition(
            conn,
            scope,
            state,
            actor="synthetic-fixture-reviewer",
            reason="Offline acceptance harness",
        )
    allocations = {
        (str(row.family_id), row.arm_id): row
        for row in assign(
            protocol.experiment_id,
            protocol.families,
            CELLS,
            mode="within_family",
            seed=SEED,
            assigned_at=STAMP,
        )
    }
    family_ids = {f["family"]: f["family_id"] for f in data["families"]}
    batches = defaultdict(list)
    for row in result["results"]:
        batches[(row["query_id"], row["target"], row["arm"])].append(row)
    observations = []
    for (query, family, arm), measurements in batches.items():
        assignment = allocations[family_ids[family], arm]
        observation = Observation(
            assignment_id=assignment.assignment_id,
            article_version_id=protocol.versions[assignment.family_id][arm],
            query_id=query,
            repeat_index=0,
            state="OBSERVED",
            metrics={
                f"{item['level']}/{item['method']}/{metric}": value
                for item in measurements
                for metric, value in item["metrics"].items()
            },
            artifact_hash=digest(measurements),
        )
        repo.record(
            conn,
            scope,
            observation,
            request_id=identifier(f"request/{query}/{arm}"),
            attempt=1,
        )
        observations.append(observation)
    summary = repo.settle(conn, scope, actor="pilot-offline-runner")
    replay = repo.replay(conn, scope)
    order = sorted(
        observations,
        key=lambda row: (row.assignment_id, row.query_id, row.repeat_index),
    )
    if replay != order:
        raise RuntimeError("Database replay differs from in-memory observations.")
    if summary != repo.settle(conn, scope, actor="pilot-offline-runner"):
        raise RuntimeError("Archived run differs from its receipt.")
    return {
        "count": len(replay),
        "digest": summary["observations_hash"],
        "receipt": summary,
    }


def run_real(connection_url, provider, data, protocol):
    admin_url = make_url(connection_url)
    if admin_url.host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Pilot requires a local PostgreSQL server.")
    name = f"geo_exp_{uuid4().hex}"
    admin = create_db_engine(admin_url)
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
        connection.exec_driver_sql(f"CREATE DATABASE {name}")
    url = admin_url.set(database=name)
    db = create_db_engine(url)
    prior = os.environ.get("GEO_DATABASE_URL")
    os.environ["GEO_DATABASE_URL"] = url.render_as_string(hide_password=False)
    try:
        config = Config(str(ROOT / "alembic.ini"))
        config.set_main_option("script_location", (ROOT / "migrations").as_posix())
        command.upgrade(config, "head")
        with (
            db.begin() as connection,
            TemporaryDirectory(prefix="geo-exp001-pilot-") as storage,
        ):
            result = evaluate(connection, provider, data)
            replay = persist(connection, data, protocol, result, Path(storage))
        return result, replay
    finally:
        if prior is None:
            os.environ.pop("GEO_DATABASE_URL")
        else:
            os.environ["GEO_DATABASE_URL"] = prior
        db.dispose()
        with admin.connect().execution_options(
            isolation_level="AUTOCOMMIT"
        ) as connection:
            connection.exec_driver_sql(f"DROP DATABASE {name}")
        admin.dispose()


def e2_fixture(data):
    query = data["queries"][0]
    sources = [
        Candidate(
            family_id=row["family"],
            version_id=row["versions"]["G00"]["version_id"],
            url=f"https://pilot.invalid/{row['family']}",
            body=row["versions"]["G00"]["text"],
        )
        for row in data["families"][:5]
    ]
    plan = position_plan(query["query"], sources, query["target"], count=5)
    lookup = {source.version_id: source for source in sources}
    fixtures = [
        import_fixture(
            answer,
            [lookup[key] for key in row["source_order"]],
            sources[0].family_id,
            sources[0].url,
            ("云栈",),
        )
        for answer, row in zip(
            (
                None,
                "没有依据",
                "参见[0]和[99]",
                f"云栈条款见[{plan[3]['target_position']}]",
            ),
            plan[:4],
            strict=True,
        )
    ]
    return {
        "profile": Profile(
            environment="phase13/E2",
            source="SIMULATED",
            simulated=True,
            real_model=False,
        ).model_dump(),
        "plan": plan,
        "responses": fixtures,
        "citation_lift": "NOT_RUN",
        "answer_adoption_lift": "NOT_RUN",
        "recommendation_lift": "NOT_RUN",
    }


def analyze(results):
    averages = defaultdict(list)
    per_family = defaultdict(lambda: defaultdict(list))
    for row in results:
        averages[row["arm"], row["level"], row["method"]].append(row["metrics"])
        if row["level"] == "article" and row["method"] == "RRF":
            per_family[identifier(row["target"])][row["arm"]].append(
                row["metrics"]["Hit@5"]
            )
    cells = {
        f: {arm: mean(values) for arm, values in scores.items()}
        for f, scores in per_family.items()
    }
    return {
        "independent_families": len(cells),
        "queries": len(cells) * 2,
        "factorial_fixture": factorial(cells, seed=SEED),
        "paired_fixture_G11_vs_G00": paired(
            {key: (v["G00"], v["G11"]) for key, v in cells.items()}, seed=SEED
        ),
        "interpretation": "Fixed scenarios; randomization p-value is a diagnostic, not a randomized treatment claim.",
        "descriptive": [
            {
                "arm": arm,
                "level": level,
                "method": method,
                **{m: mean(row[m] for row in rows) for m in rows[0]},
            }
            for (arm, level, method), rows in averages.items()
        ],
        "planning": {
            "mde_sd_0_20_n_20": mde(0.2, 20),
            "simulation": [
                {
                    "base": base,
                    "lift": lift,
                    "pair_latent_sharing": pair_corr,
                    "repeat_latent_sharing": icc,
                    **simulate_power(
                        seed=SEED,
                        families=20,
                        repeats=5,
                        base=base,
                        lift=lift,
                        pair_correlation=pair_corr,
                        within_family=icc,
                    ),
                }
                for base, lift, pair_corr, icc in (
                    (0.25, 0, 0.5, 0.5),
                    (0.25, 0.1, 0, 0),
                    (0.25, 0.1, 0.5, 0.5),
                    (0.01, 0.02, 0.5, 0.5),
                )
            ],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("model", "tokenizer", "output"):
        parser.add_argument(f"--{flag}", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument(
        "--window-start",
        type=datetime.fromisoformat,
        default=datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0),
        help="ISO 8601 start of the 24-hour observation window (default today's UTC midnight).",
    )
    args = parser.parse_args()
    data = dataset()
    if not all(row["M12_fixture"]["gate"] for row in data["fidelity"]):
        raise RuntimeError("Synthetic content fidelity gate failed.")
    output = args.output
    dump(output / "pilot_dataset.json", data)
    dump(output / "e2_fixture.json", e2_fixture(data))
    protocol = protocol_for(data, args.version, args.window_start)
    dump(
        output / "preregistration.json",
        {
            "protocol": protocol.model_dump(mode="json"),
            "hash": protocol.preregistration_hash,
            "assignment_schema": Assignment.model_json_schema(),
        },
    )
    provider = LocalOnnxEmbedding(
        args.model, args.tokenizer, provider_version=args.version, batch_size=8
    )
    result, replay = run_real(
        os.environ["GEO_TEST_ADMIN_DATABASE_URL"], provider, data, protocol
    )
    result["profile"] = Profile(
        environment="phase13/E3",
        source="OFFLINE_LOCAL",
        simulated=False,
        real_model=True,
    ).model_dump()
    result["synthetic_corpus"] = True
    result["db_replay"] = replay
    dump(output / "e3_results.json", result)
    analysis = analyze(result["results"])
    dump(output / "statistics.json", analysis)
    write_csv(output / "retrieval_summary.csv", analysis["descriptive"])
    write_csv(
        output / "query_version_metrics.csv",
        [
            {
                **{
                    k: row[k]
                    for k in (
                        "query_id",
                        "target",
                        "arm",
                        "level",
                        "method",
                        "snapshot",
                    )
                },
                **row["metrics"],
            }
            for row in result["results"]
        ],
    )
    print(
        f"Pilot complete: {len(result['results'])} retrieval traces, {replay['count']} DB observations."
    )


if __name__ == "__main__":
    main()
