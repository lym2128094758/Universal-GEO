from geo.studio.flow import choices


def test_studio_does_not_offer_markdown_heading_inside_fenced_code():
    source = "# 手册\n\n```text\n### 示例内字符\n```\n\n### 正文章节\n\n原文内容。"
    state = {
        "text": source,
        "format": "markdown",
        "frozen": [],
        "edited": [],
        "done": [],
        "bindings": {},
    }
    context = {
        "space": "test",
        "queries": ["正文章节", "示例内字符"],
        "strategies": [],
        "paused": [],
        "facts": [],
        "mode": "自动推荐",
    }
    picks, _ = choices(state, context, set())
    headings = {row["target"] for row in picks.values() if row["operation"] == "OP_11A"}
    assert headings == {"### 正文章节"}
