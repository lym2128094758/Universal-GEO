from scripts.mvp_clause_trial import guard
from scripts.mvp_transfer import address_review, evidence_gap


def test_preservation_does_not_authorize_reordered_clauses():
    assert guard("设备重启，继续运行。", "继续运行，设备重启。")["literal_complete"]
    assert not guard("设备重启，继续运行。", "设备重启，继续运行。")[
        "authorized_for_save"
    ]
    assert not guard("设备重启，继续运行。", "设备重启。")["literal_complete"]
    assert evidence_gap("设备怎样重启？", "设备按键重启。", "另见厂商手册。") == (1, 1)


def test_address_fields_and_unknown_owner():
    s = "车站机关地址：测试路5号，邮编123456。"
    t = "样本站机关地址位于测试路5号，邮编123456。"
    assert address_review(s, t) == "ADDRESS_FIELDS_PRESERVED_OWNER_NEEDS_REVIEW"
    assert address_review(s, t.replace("5号", "7号")) == "ADDRESS_CHANGED"
    assert address_review(s, t.replace("123456", "654321")) == "ADDRESS_CHANGED"
    assert address_review(s, "该站服务多个地区。") == "ADDRESS_EDIT_UNPROVEN"
