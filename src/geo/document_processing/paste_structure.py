"""Conservative structure hints for pasted documents; offsets are owned by IR."""

import re
from dataclasses import dataclass

BOLD = re.compile(r"\*\*([^*]+)\*\*")
STAMP = re.compile(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}(?:\s+\d{2}:\d{2}(?::\d{2})?)?")
MEDIA = re.compile(r"(!?)\[([^]]*)\]\((https?://[^\s)]+)\)\\?", re.IGNORECASE)
IMAGE_EXT = re.compile(r"\.(?:png|jpe?g|webp|gif|avif)(?:[?#].*)?$", re.IGNORECASE)
UI = {"分享至", "分享到", "复制链接", "返回顶部"}
BODY_END = re.compile(r"[。；;！!]$")


@dataclass(frozen=True)
class Hint:
    kind: str
    visible: str
    role: str
    level: int | None = None
    url: str | None = None


def image_link(line: str) -> re.Match | None:
    match = MEDIA.fullmatch(line.strip())
    return match if match and (match[1] or IMAGE_EXT.search(match[3])) else None


def classify(
    lines: list[str], i: int, *, first_content: int, main_seen: bool, markdown: bool
) -> Hint | None:
    line = lines[i].strip()
    prev = lines[i - 1].strip() if i else ""
    nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
    near_start = i < 7
    if near_start and STAMP.fullmatch(line):
        return Hint("METADATA", line, "PUBLICATION_TIME_CANDIDATE")
    if near_start and line in UI:
        return Hint("UI_RESIDUE", line, "WEB_INTERFACE")
    if markdown and (media := image_link(line)):
        return Hint("IMAGE_LINK", media[2], "IMAGE_LINK", url=media[3])
    if markdown and i and 5 <= len(line) <= 100 and not BODY_END.search(line):
        prior = i - 1
        # Accept at most one blank separator and avoid attaching the next heading.
        if not prev:
            prior -= 1
        if (
            prior >= 0
            and image_link(lines[prior])
            and not line.startswith(("#", "**", ">", "["))
        ):
            return Hint("IMAGE_CAPTION", line, "ADJACENT_CAPTION_CANDIDATE")
    bold = BOLD.fullmatch(line) if markdown else None
    follower = lines[i + 2].strip() if i + 2 < len(lines) and not nxt else ""
    if bold and i == first_content and STAMP.fullmatch(nxt):
        return Hint("TITLE", bold[1], "PASTE_TITLE", 1)
    if (
        bold
        and main_seen
        and not prev
        and not nxt
        and 5 <= len(bold[1]) <= 48
        and len(follower) >= 10
        and not follower.startswith(("#", "**", ">", "[", "!", "-", "`", "~"))
    ):
        label = bold[1]
        if not BODY_END.search(label) and not re.search(r"https?://|[；;。]", label):
            return Hint("HEADING", label, "PASTE_BOLD_SECTION", 2)
    if i == first_content and STAMP.fullmatch(nxt) and 5 <= len(line) <= 100:
        return Hint("TITLE", line, "PASTE_TITLE", 1)
    if (
        main_seen
        and not prev
        and not nxt
        and 5 <= len(line) <= 45
        and not BODY_END.search(line)
    ):
        return Hint("PARAGRAPH", line, "POSSIBLE_SECTION_REVIEW")
    return None
