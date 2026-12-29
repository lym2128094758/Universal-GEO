"""Local preparation tests with invented documents and no model calls."""

from scripts.bt2_sample import (
    canonical,
    partitions,
    questions,
    records,
    roles,
    seal,
)
from scripts.fix001_sample import read

ARTICLE = [
    "云岭档案馆于一九九六年成立，为当地社区的志愿者提供每周三次的资料阅览服务。",
    "登记预约由档案馆前台统一办理，团体参加应首先提交书面预约申请。",
    "馆内放映室可容纳二十五人，未预约不能进馆参加定期讲解活动。",
    "南门入馆经由松林路，展览安排以档案馆当天发布的说明为准。",
]
QUERY = [
    "档案馆于哪年创立？",
    "团体怎样登记？",
    "放映室可坐几位？",
    "南门从哪条路进入？",
]
ANSWER = ["一九九六年", "书面预约申请", "二十五人", "松林路"]


def sample():
    paragraphs = [
        {
            "context": value,
            "qas": [
                {
                    "question": QUERY[i],
                    "id": f"qa{i}",
                    "answers": [
                        {"text": ANSWER[i], "answer_start": value.index(ANSWER[i])}
                    ],
                }
            ],
        }
        for i, value in enumerate(ARTICLE)
    ]
    article = {"title": "云岭档案馆", "paragraphs": paragraphs}
    raw = {"data": [article]}
    return records(raw)[article["title"]], "\n\n".join(ARTICLE)


def test_question_offsets_and_known_exclusions():
    paragraphs, body = sample()
    refs = questions(paragraphs, body, {canonical(QUERY[2])}, {"qa3"})
    assert [r["id"] for r in refs] == ["qa0", "qa1"]
    for r in refs:
        a, b = r["source_range"]
        assert body[a:b] == r["fact"]
        assert all(alias in r["fact"] for alias in r["answers"])


def test_ambiguous_source_or_missing_answer_is_excluded():
    paragraphs, body = sample()
    repeated = body + "\n\n" + ARTICLE[0]
    assert all(r["id"] != "qa0" for r in questions(paragraphs, repeated, set(), set()))
    original = paragraphs[0][-1]["qas"][0]["answers"][0]
    original["answer_start"] = len(body) * 2
    assert all(r["id"] != "qa0" for r in questions(paragraphs, body, set(), set()))


def test_natural_split_cannot_depend_on_opportunity(monkeypatch):
    rows = [(f"t{k}", {"id": f"id{k}"}) for k in range(10)]
    monkeypatch.setattr("scripts.bt2_sample.opportunity", lambda x: x["id"] == "id9")
    panels = partitions(rows)
    assert panels["natural"] == rows[:8]
    assert panels["opportunity"] == rows[9:]
    monkeypatch.setattr("scripts.bt2_sample.opportunity", lambda x: False)
    assert partitions(rows)["natural"] == panels["natural"]


def test_sealed_provenance_and_design_separation(tmp_path):
    paragraphs, body = sample()
    refs = questions(paragraphs, body, set(), set())
    split = roles(refs)
    doc = {
        "id": "tmp",
        "sector": "社会服务",
        "text": body,
        "questions": [x["query"] for x in split["design"]],
    }
    stats = seal(
        tmp_path,
        [("云岭档案馆", doc)],
        {"tmp": split},
        {"云岭档案馆": [0]},
        "H",
    )
    assert stats["n"] == stats["second"] == 1
    design = read(tmp_path / "sealed/design.json")[0]
    refs = read(tmp_path / "sealed/hidden-local.json")[design["id"]]
    assert set(design) == {"id", "sector", "text", "questions"}
    assert not set(design["questions"]) & {x["query"] for x in refs["hidden"]}
    assert stats["hidden_shared_fact"] == stats["hidden_shared_answer"] == 0
