import json

import pytest

from geo.build_verify.semantic_edit import edit_kind, fresh_prose
from geo.studio.core_rewrite import execute, semantic_plan
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities

INTRO = "该系统仅适用于试验场地，操作人员需要事先登记设备信息并确认安全条件。"
BODY = "本地缓存保存此前检查通过的配置文件，设备重新启动时可以直接读取上次记录。"
END = "如果资料不全，申请人应当在提交前向管理员索取最新的设备材料清单。"
TEXT = f"# 手册\n\n{INTRO}\n\n## 存储\n\n### 缓存\n\n{BODY}\n\n## 附录\n\n{END}"
QUESTION = "手册的“存储”一节介绍哪些信息？"


def make_plan(text=TEXT, queries=(QUESTION,), frozen=()):
    report = diagnose(text, queries, extended=True)
    return semantic_plan(text, "markdown", queries, opportunities(report), frozen)


@pytest.mark.parametrize(
    "query",
    [
        QUESTION,
        "「缓存」一節是什么？",
        '"存储"章节说明什么？',
        "《存储》部分介绍什么？",
    ],
)
def test_section_includes_children_excludes_lead_and_next_peer(query):
    plan = make_plan(queries=[query])
    assert plan["picked"]["original_evidence"] == BODY
    assert plan["section_status"] == "RESOLVED"
    assert not make_plan(queries=[query], frozen=[plan["picked"]["editable_scope"]])[
        "picked"
    ]


@pytest.mark.parametrize(
    "text,queries,status",
    [
        (TEXT, ["“缺失”一节写什么？"], "MISSING"),
        (TEXT + "\n\n## 存储\n\n" + END, [QUESTION], "AMBIGUOUS"),
        (TEXT, [QUESTION, "“附录”一节介绍什么？"], "AMBIGUOUS"),
        (TEXT.replace(BODY, "短段。"), [QUESTION], "RESOLVED"),
    ],
)
def test_no_unrelated_fallback(text, queries, status):
    plan = make_plan(text, queries)
    assert plan["section_status"] == status
    assert not plan["picked"]
    assert execute(text, "markdown", queries, [], plan)["model_calls"] == 0


def test_revalidate_before_any_inference():
    plan = make_plan()
    with pytest.raises(ValueError, match="查询"):
        execute(TEXT, "markdown", ["普通问题"], [], plan, local_model=object())
    with pytest.raises(ValueError, match="冻结"):
        execute(
            TEXT,
            "markdown",
            [QUESTION],
            [plan["picked"]["editable_scope"]],
            plan,
            local_model=object(),
        )
    old = make_plan(queries=[])
    assert old["picked"]["original_evidence"] in (INTRO, END)
    with pytest.raises(ValueError, match="超出指定章节"):
        execute(
            TEXT,
            "markdown",
            [QUESTION],
            [],
            plan | {"picked": old["picked"]},
            local_model=object(),
        )
    plan.pop("query_hashes")
    with pytest.raises(ValueError, match="旧计划"):
        execute(TEXT, "markdown", [QUESTION], [], plan, local_model=object())


@pytest.mark.parametrize(
    "before,after,kind",
    [
        ("甲 乙", "甲乙", "WHITESPACE_ONLY"),
        ("a b", "ab", "WHITESPACE_ONLY"),
        ("**项目**清单", "项目清单", "MARKUP_ONLY"),
        ("相同", "相同", "UNCHANGED"),
        ("-3.2", "3.2", "TEXT_CHANGE"),
        ("3.2", "32", "TEXT_CHANGE"),
        ("甲因此改变", "甲改变", "TEXT_CHANGE"),
    ],
)
def test_surface_classification_cannot_approve(before, after, kind):
    assert edit_kind(before, after) == kind
    result = fresh_prose(before, after, after, 0, len(before))
    assert not result["authorized_for_save"]
    if kind != "TEXT_CHANGE":
        assert not result["semantic_review_eligible"]


def test_whitespace_draft_is_not_a_candidate_and_cannot_override_frozen():
    class Fake:
        status_code = 200

        def post(self, *args, **kwargs):
            return self

        def json(self):
            content = json.dumps({"replacement": BODY.replace("重新", "重 新")})
            return {
                "choices": [{"finish_reason": "stop", "message": {"content": content}}]
            }

    receipt = execute(
        TEXT,
        "markdown",
        [QUESTION],
        [],
        make_plan(),
        local_model=Fake(),
        independent_nli=object(),
    )
    assert receipt["status"] == "NO_SUBSTANTIVE_EDIT"
    assert receipt["retained"] == TEXT and receipt["candidate"] is None
    assert receipt["adjudication"]["edit_kind"] == "WHITESPACE_ONLY"
    assert (
        fresh_prose(
            BODY, BODY + " ", BODY + " ", 0, len(BODY), frozen=[(0, len(BODY))]
        )["status"]
        == "BLOCKED"
    )


def test_causal_context_loss_is_flagged_only_with_omission_evidence():
    from geo.build_verify.semantic_edit import missing_causal_context

    reason = "雨水持续冲刷导致山区桥梁整个桥面塌陷"
    conclusion = "沿线车辆必须选择其他路线通行。"
    before = reason + "，因此" + conclusion
    assert not missing_causal_context(before, reason + "。" + conclusion)
    result = fresh_prose(before, conclusion, conclusion, 0, len(before))
    assert "CAUSAL_CONTEXT_OMISSION_RISK" in result["guard_findings"]
    assert result["status"] == "BLOCKED"


def test_studio_api_uses_section_plan_and_abstains_without_loading_model():
    from fastapi.testclient import TestClient

    from geo.studio.api import studio
    from scripts.run_pipeline099 import offline_database

    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):
        space = "named-section"
        assert client.post("/api/projects", json={"name": space}).status_code == 200
        request = {"space": space, "name": "guide"}
        article = {
            "name": "guide",
            "text": TEXT,
            "format": "markdown",
            "query": QUESTION,
            "frozen": [],
        }
        assert (
            client.post(
                "/api/save", json=request | {"kind": "article", "body": article}
            ).status_code
            == 200
        )
        request.update(revision=1, queries=[QUESTION])
        plan = client.post("/api/flow/semantic/plan", json=request).json()
        assert plan["picked"]["original_evidence"] == BODY
        request.update(queries=["“未写的部分”一节介绍什么？"])
        empty = client.post("/api/flow/semantic/plan", json=request).json()
        assert empty["section_status"] == "MISSING"
        result = client.post(
            "/api/flow/semantic/run",
            json={"space": space, "plan": empty["id"], "approve": True},
        ).json()
        assert result["model_calls"] == 0 and result["retained"] == TEXT
        assert not result["publication"]
