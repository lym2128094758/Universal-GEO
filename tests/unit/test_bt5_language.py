import pytest

from geo.studio.bt5_gateway import request
from geo.studio.bt5_language import analyze, bind, structure

SOURCE = "远山学校于2010年由甲机构和乙机构联合创办，2018年迁至长沙。"
Q = "这所学校最初是谁创办的？"
PROPOSED = {
    "subject": "远山学校",
    "relation": "创办",
    "direction": "反向",
    "type": "机构",
    "time": "2010年",
    "premise": "",
    "answer": "甲机构和乙机构",
    "quote": SOURCE,
    "dependency": "",
}


def test_original_open_relation():
    r = bind(SOURCE, Q, PROPOSED)
    assert r["answer"] == "甲机构和乙机构" and r["original_query"] == Q
    assert r["evidence"][0]["start"] == 0 and r["grade"] == "QE3"
    assert not r["authorized"] and r["required_facts"]


@pytest.mark.parametrize(
    "mod",
    [
        {"answer": "甲机构"},
        {"answer": "长沙"},
        {"subject": "另一学校"},
        {"quote": "远山学校由甲机构创办。"},
        {"direction": "正向"},
        {"relation": "迁至"},
        {"dependency": "凭空补充"},
    ],
)
def test_incomplete_or_unbound(mod):
    assert bind(SOURCE, Q, PROPOSED | mod)["grade"] not in ("QE3", "QE4")


def test_revision_and_direction():
    assert bind(SOURCE + "\n\n前述创办信息已撤销。", Q, PROPOSED)["grade"] not in (
        "QE3",
        "QE4",
    )
    assert bind(SOURCE, "甲机构创办了哪所学校？", PROPOSED)["grade"] not in (
        "QE3",
        "QE4",
    )


def test_structure_and_fallback():
    s = "# 标题\n\n> 引用\n- 列表\n|项|值|\n注：例外"
    assert [s[x["start"] : x["end"]] for x in structure(s)] == s.splitlines()[
        :1
    ] + s.splitlines()[2:]
    r = analyze(SOURCE, [Q], proposals=[{}])
    assert r["bindings"][0]["bt5"]["missing"] and r["document_version"]


def test_cross_check_no_override():
    a = bind(SOURCE, Q, PROPOSED, second=PROPOSED)
    assert a["grade"] != "QE4"
    assert not a["authorized"]


class Reply:
    def raise_for_status(self):
        pass

    def json(self):
        return {
            "choices": [
                {"message": {"content": '{"text":"甲"}'}, "finish_reason": "stop"}
            ],
            "usage": {"completion_tokens": 5},
        }


class Client:
    calls = 0

    def post(self, *args, **kwargs):
        self.calls += 1
        return Reply()


def test_cache_identity(tmp_path):
    c = Client()

    def issue(task):
        return request(
            lambda: (c, {"version": "v1"}),
            "m",
            "v1",
            task,
            "abc",
            revision="1",
            limit=12,
            fields=["text"],
            cache=tmp_path,
        )

    assert issue("EDIT_GENERATION")["response"]["parsed"] == {"text": "甲"}
    assert issue("EDIT_GENERATION")["cached"]
    assert not issue("ANSWER_GENERATION")["cached"]
    assert c.calls == 2
    with pytest.raises(ValueError):
        issue("UNKNOWN")


def test_evidence_direction_is_not_just_cooccurrence():
    s = "甲公司收购乙公司。"
    q = "乙公司收购了哪家公司？"
    m = PROPOSED | {
        "subject": "乙公司",
        "relation": "收购",
        "direction": "正向",
        "answer": "甲公司",
        "quote": s,
        "type": "公司",
    }
    assert bind(s, q, m)["grade"] not in ("QE3", "QE4")


def test_wrong_date_in_different_event():
    s = "星河展馆于2001年成立，2015年迁至长沙。"
    m = PROPOSED | {
        "subject": "星河展馆",
        "relation": "成立",
        "direction": "正向",
        "answer": "2015年",
        "quote": s,
        "type": "时间",
    }
    assert bind(s, "星河展馆哪一年成立？", m)["grade"] not in ("QE3", "QE4")


def test_source_qualification_is_preserved():
    s = "甲馆开放时间为8点至18点，仅限工作日。"
    m = PROPOSED | {
        "subject": "甲馆",
        "relation": "开放时间",
        "direction": "正向",
        "answer": "8点至18点",
        "quote": s.split("，")[0],
        "type": "时间",
    }
    assert bind(s, "甲馆开放时间是什么？", m)["grade"] not in ("QE3", "QE4")


def test_analyst_must_not_attach_answer_to_other_subject():
    s = "东城中心面积为120平方米，西城中心面积为450平方米。"
    m = PROPOSED | {
        "subject": "东城中心",
        "relation": "面积",
        "direction": "正向",
        "answer": "450平方米",
        "quote": s,
        "type": "面积",
    }
    assert bind(s, "东城中心的面积是多少？", m)["grade"] not in ("QE3", "QE4")


@pytest.mark.parametrize(
    ("s", "q", "entity", "answer", "rel"),
    [
        (
            "甲区与乙区合并成为新区。",
            "新区由甲区以及哪个区合并而成？",
            "新区",
            "甲区",
            "合并",
        ),
        (
            "环形站是换乘站的其中一种形式。",
            "什么建筑的其中一种形式为环形站？",
            "环形站",
            "环形站",
            "其中一种形式",
        ),
        (
            "沿海地区属于季风气候。",
            "沿海地区依据国际气候分类属于哪一种气候？",
            "沿海地区",
            "季风气候",
            "气候分类",
        ),
    ],
)
def test_known_argument_and_missing_standard(s, q, entity, answer, rel):
    m = PROPOSED | {"subject": entity, "relation": rel, "answer": answer, "quote": s}
    assert bind(s, q, m)["grade"] not in ("QE3", "QE4")
