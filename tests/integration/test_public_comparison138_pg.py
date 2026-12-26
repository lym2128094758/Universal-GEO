"""Keep public numeric projections separate from exclusive fact injection."""

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from scripts.epa_panel138 import METRICS, article
from scripts.run_parameter_studio138 import run_case


def test_public_comparison_full_version_binding_and_guards(db):
    command.upgrade(Config("alembic.ini"), "head")
    common = {
        "MODEL_TYPE_INDEX": "71",
        "DRIVE_SYSTEM": "F",
        "FUEL_USAGE": "G",
        "TRANS_TYPE_DESC": "Manual",
    }
    first = common | {METRICS[0][0]: "28", METRICS[1][0]: "37"}
    second = common | {
        "MODEL_TYPE_INDEX": "72",
        METRICS[0][0]: "25",
        METRICS[1][0]: "34",
    }
    case = article(("CHECK", "研究示例", "LocalBoard", "F", "G"), first, second)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, payload):
            response = client.post("/api/" + route, json=payload)
            response.raise_for_status()
            return response.json()

        positive = run_case(post, case, "public-comparison", "approved")
        assert positive["table"]["proof"]["dimensions"] == [2, 2]
        assert positive["note"]["proof"]["authorized_claim"] == case["note"]
        assert positive["note"]["proof"]["table_column"] == 2
        assert positive["note"]["status"] == "PASS"
        assert not positive["repeat_table_available"]
        for state in ("no_grant", "altered_reading"):
            blocked = run_case(post, case, "public-" + state, state)
            assert blocked["table"]["status"] == "UNAVAILABLE"
        wrong = run_case(post, case, "public-wrong-version", "wrong_note_version")
        assert wrong["table"]["status"] == "PASS"
        assert wrong["note"]["status"] == "UNAVAILABLE"
