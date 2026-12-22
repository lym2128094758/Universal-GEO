"""Render the identical persisted local edits as structured data and Markdown."""

from difflib import unified_diff


def markdown_diff(patches: list[dict]) -> str:
    lines = ["# Local edit audit", ""]
    for patch in patches:
        lines.extend(
            [
                f"## {patch['step_order']} · {patch['strategy_id']} · {patch['operation_id']}",
                "",
                f"Original UTF-8 bytes [{patch['original_byte_start']}, {patch['original_byte_end']})",
                "",
                "    "
                + "\n    ".join(
                    unified_diff(
                        patch["before"].splitlines(),
                        patch["after"].splitlines(),
                        fromfile="original",
                        tofile="candidate",
                        lineterm="",
                    )
                ),
                "",
            ]
        )
    return "\n".join(lines)
