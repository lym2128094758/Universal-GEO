"""One-shot synthetic connection check. Never sends an article or retries."""

import argparse
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from geo.infrastructure.db.session import create_db_engine
from geo.infrastructure.llm.adapter import (
    Capabilities,
    LLMRequest,
    Message,
    Model,
    ModelError,
)
from geo.infrastructure.llm.authorization import Authorization, request_fingerprint
from geo.infrastructure.llm.budget import Price, tenant_connection
from geo.infrastructure.llm.inkstone import PROVIDER, local_config
from geo.infrastructure.llm.openai_compat import OpenAICompatible

MODEL = "deepseek-v4.1-flash-1214"
PRICE = Price(Decimal(1000), Decimal(4000), Decimal(1000))
INPUT_BOUND = 2048
OUTPUT_BOUND = 64
LIMIT = Decimal(100)
EXPECTED = "青岑工坊连接成功"
PROMPT = f"这是虚构场景。只输出这句话：{EXPECTED}"


def _record(path: Path, evidence: dict) -> None:
    # Exclusive creation keeps a restart or concurrent process from spending again.
    with path.open("x", encoding="utf-8") as output:
        json.dump(evidence, output, ensure_ascii=False, indent=2)
        output.flush()
        os.fsync(output.fileno())


def make_request(project_id: UUID, material_id: UUID) -> LLMRequest:
    return LLMRequest(
        project_id=project_id,
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content=PROMPT),),
        max_tokens=OUTPUT_BOUND,
        prompt_template_version="geo-model-001b-probe-v1",
        material_ids=(material_id,),
    )


def authorize_isolated_probe(request: LLMRequest, model: Model, tenant: UUID) -> None:
    url = make_url(os.environ["GEO_MODEL_001B_TEST_DATABASE_URL"])
    if (
        url.host not in {"127.0.0.1", "::1"}
        or not url.database
        or not url.database.startswith("geo_test_")
        or url.query
    ):
        raise ModelError("ERR_PROBE_ISOLATION_UNCONFIRMED")
    engine = create_db_engine(url)
    try:
        with tenant_connection(engine, tenant) as db:
            exists = db.exec_driver_sql(
                "SELECT EXISTS(SELECT 1 FROM geo_core.content_portfolios "
                "WHERE tenant_id=%s AND portfolio_id=%s AND portfolio_name=%s)",
                (tenant, request.project_id, "GEO-MODEL-001-B isolated probe"),
            ).scalar_one()
        if not exists:
            raise ModelError("ERR_PROBE_ISOLATION_UNCONFIRMED")
        Authorization(engine).check(tenant, request, model, None)
    finally:
        engine.dispose()


def run(directory: Path, adapter: OpenAICompatible, request: LLMRequest) -> dict:
    preauthorized = PRICE.ceiling(adapter.model, request)
    if preauthorized > LIMIT or adapter.model.capabilities.max_context != INPUT_BOUND:
        raise ModelError("ERR_PROBE_BUDGET")
    directory.mkdir(parents=True, exist_ok=True)
    reservation = {
        "trace_id": str(request.trace_id),
        "synthetic_only": True,
        "requested_model": MODEL,
        "request_sha256": request_fingerprint(request, adapter.model, None),
        "reserved_ink_points": str(preauthorized),
        "input_token_bound": INPUT_BOUND,
        "max_tokens": OUTPUT_BOUND,
        "maximum_attempts": 1,
        "reserved_at": datetime.now(UTC).isoformat(),
    }
    try:
        _record(directory / "reservation.json", reservation)
    except FileExistsError:
        raise ModelError("ERR_PROBE_ALREADY_RESERVED") from None
    try:
        result = adapter.generate(request, None, timeout=30)
        usage = result.usage
        if (
            usage.source != "provider"
            or usage.prompt_tokens is None
            or usage.completion_tokens is None
            or usage.prompt_tokens > INPUT_BOUND
            or usage.completion_tokens > OUTPUT_BOUND
            or usage.total_tokens != usage.prompt_tokens + usage.completion_tokens
        ):
            raise ModelError("ERR_PROBE_USAGE_UNCONFIRMED", ambiguous=True)
        cost = PRICE.charge(usage)
        if cost is None or cost > preauthorized:
            raise ModelError("ERR_PROBE_RESERVATION_EXCEEDED", ambiguous=True)
        outcome = {
            "status": "PENDING_CONSOLE_RECONCILIATION",
            "response_model": result.model,
            "expected_chinese_response": result.text.strip() == EXPECTED,
            "clean_completion": result.finish_reason == "stop",
            "usage": usage.model_dump(),
            "usage_cost_upper_bound_ink_points": str(cost),
            "console_charge_ink_points": None,
            "latency_ms": result.latency_ms,
        }
    except ModelError as error:
        outcome = {"status": "RECONCILIATION_REQUIRED", "error_code": error.code}
    receipt = reservation | outcome | {"attempts": 1, "continuation_allowed": False}
    _record(directory / "receipt.json", receipt)
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-output-limit",
        action="store_true",
        help="Confirm that this account/model enforces max_tokens for billed output.",
    )
    parser.add_argument(
        "--describe-request",
        action="store_true",
        help="Print the approval fingerprint locally without credentials or network.",
    )
    args = parser.parse_args()
    try:
        model = Model(
            provider=PROVIDER,
            name=MODEL,
            external=True,
            config_version="geo-model-001b-user-console-1000-4000-v1",
            capabilities=Capabilities(
                max_context=INPUT_BOUND, max_output=OUTPUT_BOUND, concurrency=1
            ),
        )
        if not args.describe_request:
            base, configured_model, credential = local_config()
            if configured_model != MODEL or not credential:
                raise ModelError("ERR_PROBE_CREDENTIAL_OR_MODEL_MISSING")
            if not args.confirm_output_limit:
                raise ModelError("ERR_PROBE_OUTPUT_LIMIT_UNCONFIRMED")
        request = make_request(
            UUID(os.environ["GEO_MODEL_001B_TEST_PROJECT"]),
            UUID(os.environ["GEO_MODEL_001B_TEST_MATERIAL"]),
        )
        if args.describe_request:
            print(request_fingerprint(request, model, None))
            return 0
        tenant = UUID(os.environ["GEO_MODEL_001B_TEST_TENANT"])
        authorize_isolated_probe(request, model, tenant)
        adapter = OpenAICompatible(
            model, base, credential, require_reported_model=True
        )
        directory = Path(os.environ["LOCALAPPDATA"]) / "UniversalGEO" / "GEO-MODEL-001-B"
        receipt = run(directory, adapter, request)
    except (KeyError, OSError, ValueError, ModelError, SQLAlchemyError) as error:
        print(error.code if isinstance(error, ModelError) else "ERR_PROBE_LOCAL_CONFIG")
        return 1
    print(receipt["status"])
    print(directory / "receipt.json")
    return 0 if receipt["status"] == "PENDING_CONSOLE_RECONCILIATION" else 1


if __name__ == "__main__":
    raise SystemExit(main())
