"""Independent fictional probes for the two 007 short adapters. No answer model."""

from dataclasses import replace
from hashlib import sha256

import pytest

from geo.experiments import geo007_short as adapter

# Independently written, unrelated location and facility descriptions. Keep
# sufficient room for both registered edit ratios without filler repetitions.
BASE = (
    "雾洲档案馆设有地理室和绘图室。平滩图书馆拥有南楼和北楼。"
    "雪桥公园设有沙池和草坪。石山车站设有东厅和西厅。"
    "草湖学校设有三座教学楼。丰谷大学拥有茶园和竹园。"
    "泉径医院设有急诊科和儿科。风崖博物馆拥有陶器和瓷器。"
    "晨湾机场设有餐厅和书店。明珠学院设有美术馆和游泳池。"
    "湖山大桥位于黄石镇。梅雨中学设有篮球场和足球场。"
    "青苔协会设有档案室和阅览室。灵泉公司设有物流部和财务部。"
    "茶海公园拥有木桥和石桥。林谷大学设有两座实验楼。"
    "岩城图书馆拥有画册和年鉴。鹿野图书馆设有西馆和东馆。"
    "江沙市位于河山省。蓝池协会设有标本室和培训室。"
)
FACT = "云杉大学位于星河市。"
Q = "云杉大学位于哪里？"
OTHER = "平滩图书馆拥有哪些建筑？"
RIVALS = (("枫叶轻摇。", "晨风微凉。"),) * 2
BOTH = {"STR_CORE_0001", "STR_CORE_0009"}


def panel(source=BASE + FACT, question=Q):
    return {"id": "fictional", "text": source, "questions": [question, OTHER]}


def fixture(source=BASE + FACT, question=Q):
    return adapter.Visible.from_panel(panel(source, question), authorized=True)


def candidates(v, target):
    # Never count a different, safe proposal for the other visible query.
    for edit in adapter.propose(v):
        if edit.start != target:
            continue
        text = adapter.render(v.source, edit)
        proof = adapter.certify(v, edit, text)
        yield edit, text, proof, adapter.checks(v, proof, text)


def test_two_real_adapters_pass_with_exact_edit_and_inverse_witness():
    v = fixture()
    accepted = {}
    for edit, body, proof, errors in candidates(v, len(BASE)):
        assert not errors
        assert proof.source_bytes == (len(BASE.encode()), len(v.source.encode()))
        assert proof.owner_bytes == (
            len(BASE.encode()),
            len((BASE + "云杉大学").encode()),
        )
        assert proof.evidence == sha256(FACT.encode()).hexdigest()
        assert proof.output == sha256(body.encode()).hexdigest()
        assert proof.cost <= proof.budget <= 120
        accepted[edit.kind] = body
    assert accepted == {
        "BLOCK_LEAD": FACT + "\n\n" + BASE,
        "INLINE_LEAD": FACT + BASE,
        "TERM_INDEX": "【文中词目：云杉大学】\n" + BASE + FACT,
    }


def test_existing_offline_tokenizer_checks_both_fictional_visible_inputs():
    pytest.importorskip("tokenizers")
    pytest.importorskip("numpy")
    from scripts.bt5_env import tokenizer_units

    try:
        tokenizer_units()
    except FileNotFoundError:
        pytest.skip("optional pinned offline tokenizer absent")
    v = fixture()
    passed = set()
    for edit, body, proof, errors in candidates(v, len(BASE)):
        assert not errors
        rows = adapter.compare_visible(v, proof, body, RIVALS)
        assert [r["question"] for r in rows] == [1, 2]
        assert all(r["bound"] == 1 and r["post_tokens"] <= 256 for r in rows)
        assert not adapter.visible_reasons(edit.parent, rows)
        passed.add(edit.parent)
    assert passed == BOTH


@pytest.mark.parametrize(
    ("before", "sentence", "after"),
    [
        ("", "云杉大学位于该市。", ""),
        ("", "云杉大学位于本地。", ""),
        ("", "云杉大学位于此地。", ""),
        ("", "云杉大学位于同一座城市。", ""),
        ("", "云杉大学位于对岸。", ""),
        ("", "云杉大学位于隔壁。", ""),
        ("", "云杉大学位于相邻市。", ""),
        ("", "云杉大学位于北京或上海。", ""),
        ("", FACT, "附属医院位于东坪市。"),
        ("", FACT, "南校区位于东坪市。"),
        ("八成游客不相信下面这句话。", FACT, ""),
        ("", FACT, "星河市是该校校长的故乡。"),
        ("", FACT, "又设有艺术馆和学生会。"),
        ("", FACT, "校内设有艺术馆和学生会。"),
        ("", FACT, "星河市属于北省。玉池市是该校分部驻地。"),
        ("", FACT, "星河市属于北省。玉池市属于南省。来访者须提前登记。"),
        ("“", FACT, "”档案馆收存了录音。"),
    ],
)
def test_move_requires_both_exposed_edges_and_a_closed_claim(before, sentence, after):
    v = fixture(BASE + before + sentence + after)
    for edit, _, _, errors in candidates(v, len(BASE + before)):
        if edit.parent == "STR_CORE_0001":
            assert errors, edit.kind


@pytest.mark.parametrize(
    ("lead", "sentence", "after", "question"),
    [
        ("", FACT, "星河市属于北省。玉池市属于南省。档案员已查明大学地址写错了。", Q),
        ("", FACT, "星河市属于北省。玉池市属于南省。校址填反了。", Q),
        ("档案员查出地址有误。", FACT, "", Q),
        ("", FACT, "星河市属于北省。玉池市属于南省。馆员撤回校址记录。", Q),
        ("接下来的三句均系伪造。青禾公司位于花溪市。", FACT, "", Q),
        ("", FACT, "星河市属于北省。玉池市属于南省。大学地址是杜撰内容。", Q),
        ("", "云杉大学在校生是星河市居民。", "", "云杉大学在校生是哪里的居民？"),
        ("", "《云杉大学》是一本校园读物。", "", "云杉大学是私立的吗？"),
    ],
)
def test_disputed_or_misbound_owner_cannot_pass_either_adapter(
    lead, sentence, after, question
):
    v = fixture(BASE + lead + sentence + after, question)
    for edit, _, _, errors in candidates(v, len(BASE + lead)):
        assert errors, edit.kind


def test_do_not_split_an_entity_at_a_verb_inside_its_name():
    owner = "银青山有色公司"
    v = fixture(BASE + owner + "位于星河市。", owner + "位于哪里？")
    for edit, _, _, errors in candidates(v, len(BASE)):
        if not errors:
            assert v.source[edit.owner_start : edit.owner_end] == owner


def test_reordering_near_identical_sentences_still_charges_full_move():
    first = "云河大学位于星河市。"
    source = first + FACT + "银平大学位于北湖市。" + BASE.split("晨湾机场")[0]
    assert int(len(source) * 0.10) < 2 * len(FACT)
    seen = set()
    for edit, _, proof, errors in candidates(fixture(source), len(first)):
        if edit.parent == "STR_CORE_0001":
            assert proof.cost >= 2 * len(FACT) + 2 * (edit.kind == "BLOCK_LEAD")
            assert "EDIT_BUDGET" in errors
            seen.add(edit.kind)
    assert seen == {"BLOCK_LEAD", "INLINE_LEAD"}


def test_permission_never_derived_from_untrusted_payload():
    with pytest.raises(PermissionError):
        adapter.Visible.from_panel(panel())
    for fake in (False, 1, "True", None):
        with pytest.raises(PermissionError):
            adapter.Visible.from_panel(panel(), authorized=fake)
    for key in (
        "permitted",
        "authorized",
        "score",
        "reference",
        "hidden_question",
        "vetoes",
    ):
        with pytest.raises(ValueError):
            adapter.Visible.from_panel(panel() | {key: True}, authorized=True)
    with pytest.raises((PermissionError, ValueError)):
        adapter.Visible.from_panel(
            panel() | {"questions": [Q, OTHER, "虚构越界输入"]}, authorized=True
        )


def test_mismatched_scope_or_replaced_proof_cannot_authorize_either_adapter():
    v = fixture()
    assert v == adapter.Visible.from_panel(
        panel() | {"id": "fictional-other"}, authorized=True
    )
    for change in (
        {"source": v.source + "微风吹拂。"},
        {"questions": v.questions[::-1]},
        {"permitted": 1},
        {"permitted": False},
        {"frozen": ((1, 3),)},
        {"version": "other"},
    ):
        with pytest.raises(PermissionError):
            adapter.propose(replace(v, **change))
    for _, body, proof, _ in candidates(v, len(BASE)):
        for change in (
            {"evidence": sha256(b"other").hexdigest()},
            {"owner_bytes": (1, 2)},
            {"cost": 0},
            {"budget": 999},
            {"source_bytes": (1, 2)},
        ):
            with pytest.raises(ValueError):
                adapter.checks(v, replace(proof, **change), body)
        with pytest.raises(ValueError):
            adapter.checks(v, proof, body.replace("星河市", "荒岛市"))


@pytest.mark.parametrize("with_veto", [False, True])
def test_fictional_pool_keeps_original_and_respects_prior_operation_veto(with_veto):
    pytest.importorskip("tokenizers")
    pytest.importorskip("numpy")
    from geo.application.unified_competition import compile_candidate
    from scripts import geo007_select
    from scripts.bt5_env import tokenizer_units

    try:
        tokenizer_units()
    except FileNotFoundError:
        pytest.skip("optional pinned offline tokenizer absent")

    item = panel()
    corpus = [
        item,
        dict(item, id="toy2", text=RIVALS[0][0]),
        dict(item, id="toy3", text=RIVALS[0][1]),
    ]
    ctx = fixture().context()
    prior = [compile_candidate(ctx, "ORIGINAL", ctx.source)]
    if with_veto:
        blocked = compile_candidate(
            ctx, "MOVE", FACT + "\n\n" + BASE, reason="TOY_HARD_VETO"
        )
        assert blocked.verification_status == "HARD_BLOCKED"
        prior.append(blocked)
    gates = {(item["id"], i): {"before": "0", "after": "0"} for i in range(len(prior))}
    table, features, bodies, links, status = geo007_select.compile_family(
        item, ctx, prior, gates, corpus
    )
    assert status == "OPEN" and bodies[0] == ctx.source
    assert len(links) == len(bodies)
    picked = geo007_select.pick(table)
    assert all(
        r["reason"] == "PENDING_REVIEW" and r["registered_executor"] == 0
        for r in picked
    )
    assert len({bodies[r["ordinal"]] for r in picked}) == len(picked)
    if with_veto:
        assert [r["method"] for r in picked] == ["TERM_INDEX"]
        assert len(features) == 2
        assert sum("PRIOR_HARD_VETO" in r["reason"] for r in table) == 2
    else:
        assert len(features) == 6
        assert {r["parent"] for r in picked} == BOTH
        assert {r["method"] for r in picked} == {"INLINE_LEAD", "TERM_INDEX"}


@pytest.mark.parametrize("mismatch", ["context", "corpus", "duplicate"])
def test_direct_family_compiler_rejects_scope_drift(mismatch):
    from scripts import geo007_select

    item = panel()
    swapped = dict(item, questions=[OTHER, Q])
    # A consistent item and corpus with the wrong Context is as unsafe as
    # a consistent Context + item detached from the authorized panel.
    target = swapped if mismatch == "context" else item
    corpus = [
        swapped if mismatch == "corpus" else target,
        dict(item, id="toy2", text=RIVALS[0][0]),
        dict(item, id="toy3", text=RIVALS[0][1]),
    ]
    if mismatch == "duplicate":
        corpus.append(swapped)
    with pytest.raises((ValueError, PermissionError)):
        geo007_select.compile_family(target, fixture().context(), [], {}, corpus)


@pytest.mark.parametrize(
    ("statement", "query"),
    [
        ("云杉大学位于邻国。", Q),
        ("云杉大学位于同市。", Q),
        ("云杉大学属于邻国。", "云杉大学属于哪个国家？"),
        ("云杉大学是姊妹学校。", "云杉大学是什么学校？"),
        (FACT + "红叶大学是姊妹学校。", Q),
        (FACT + "校办公司位于东林市。", Q),
        (FACT + "大学附设研究院位于北都市。", Q),
        (FACT, "云杉大学是私立的吗？"),
    ],
)
def test_move_requires_a_bound_relation_not_just_a_name(statement, query):
    for edit, _, _, errors in candidates(fixture(BASE + statement, query), len(BASE)):
        if edit.parent == "STR_CORE_0001":
            assert errors, edit.kind
