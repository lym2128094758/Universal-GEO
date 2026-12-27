from geo.studio.rd4_trial import preview


def test_preview_guardrails():
    source = {
        "text": "远山空调在室温下的额定功率为二十千瓦。远山空调适用于仓库。",
        "format": "markdown",
        "frozen": [],
    }
    qs = ["远山空调的额定功率是多少？", "远山空调用于哪里？"]
    r = preview(source, qs, [])
    assert r["proposals"] and r["decision"] == "NO_OP"
    assert preview(source, qs, [r["diagnosis"]["strategy"]], True)["status"] == "PAUSED"
    assert preview(source | {"frozen": [[0, 5]]}, qs, [], True)["status"] == "FROZEN"
    assert all(not v["authorized_for_save"] for v in r["proposals"])
