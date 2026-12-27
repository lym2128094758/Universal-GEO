from scripts.rd2_envelope293 import unframe


def test_single_exact_json_envelope_only():
    payload = '{"replacement":"甲"}'
    valid = "```json\n" + payload + "\n```"
    assert unframe(valid) == payload
    for x in (
        valid + valid,
        "foo" + valid,
        valid + "解释",
        valid.replace("甲", '甲","replacement":"乙'),
        valid.replace("甲", "`"),
        valid.replace("json", "py"),
    ):
        assert unframe(x) == x
