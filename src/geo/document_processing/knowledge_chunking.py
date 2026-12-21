"""Deterministic Unicode slicing with section and Markdown fence preservation."""

import json
import re
from dataclasses import asdict, dataclass
from hashlib import sha256

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
TOKENS = re.compile(r"[\u3400-\u9fff]|[^\W\u3400-\u9fff]+|[^\s\w]", re.UNICODE)


@dataclass(frozen=True)
class ChunkPolicy:
    chunk_size: int = 850
    chunk_overlap: int = 80
    min_chunk_size: int = 120
    max_chunk_size: int = 1600

    def __post_init__(self) -> None:
        if not (
            0 <= self.chunk_overlap < self.chunk_size
            and 0
            < self.min_chunk_size
            <= self.chunk_size
            <= self.max_chunk_size
            <= 16_384
        ):
            raise ValueError("Invalid chunk policy.")

    @property
    def version(self) -> str:
        settings = json.dumps(asdict(self), sort_keys=True).encode()
        return "deterministic-v2:" + sha256(settings).hexdigest()[:16]


@dataclass(frozen=True)
class Chunk:
    chunk_index: int
    section_title: str
    chunk_text: str
    chunk_sha256: str
    token_count: int
    heading_breadcrumb: str


def _table_delimiter(line: str) -> bool:
    cells = line.strip().strip("|").split("|")
    return len(cells) > 1 and all(
        re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in cells
    )


def slice_document(
    text: str, policy: ChunkPolicy, *, markdown: bool = True
) -> list[Chunk]:
    """Pack prose by section. Long fenced blocks fail closed instead of being cut."""
    chunks: list[Chunk] = []
    section = ""
    headings: dict[int, str] = {}
    prose: list[str] = []
    fenced: list[str] = []
    table: list[str] = []
    marker = ""

    def emit(value: str) -> None:
        if not value.strip():
            return
        chunks.append(
            Chunk(
                len(chunks),
                section,
                value,
                sha256(value.encode()).hexdigest(),
                max(1, len(TOKENS.findall(value))),
                " / ".join(headings.values()),
            )
        )

    def flush() -> None:
        value = "\n".join(prose).strip()
        prose.clear()
        while len(value) > policy.chunk_size:
            if len(value) <= min(
                policy.max_chunk_size, policy.chunk_size + policy.min_chunk_size
            ):
                break
            end = policy.chunk_size
            boundary = max(
                value.rfind("\n", policy.min_chunk_size, end),
                value.rfind(" ", policy.min_chunk_size, end),
            )
            if boundary > policy.chunk_overlap:
                end = boundary + 1
            emit(value[:end])
            value = value[end - policy.chunk_overlap :]
        emit(value)

    def emit_table() -> None:
        body = "\n".join(table)
        if len(body) > policy.max_chunk_size:
            raise ValueError("A table exceeds the configured maximum.")
        emit(body)
        table.clear()

    lines = text.split("\n")
    for index, line in enumerate(lines):
        fence = FENCE.match(line) if markdown else None
        if table:
            if "|" in line and not fence:
                table.append(line)
                continue
            emit_table()
        if marker:
            fenced.append(line)
            if (
                fence
                and fence.group(1)[0] == marker[0]
                and len(fence.group(1)) >= len(marker)
                and not line[fence.end() :].strip()
            ):
                block = "\n".join(fenced)
                if len(block) > policy.max_chunk_size:
                    raise ValueError(
                        "A Markdown code block exceeds the configured maximum."
                    )
                emit(block)
                fenced.clear()
                marker = ""
        elif fence:
            flush()
            marker = fence.group(1)
            fenced.append(line)
        elif markdown and (heading := HEADING.match(line)):
            flush()
            level = len(heading.group(1))
            section = heading.group(2)
            headings = {key: title for key, title in headings.items() if key < level}
            headings[level] = section
            prose.append(line)
        elif (
            markdown
            and "|" in line
            and index + 1 < len(lines)
            and _table_delimiter(lines[index + 1])
        ):
            flush()
            table.append(line)
        else:
            prose.append(line)
    if marker:
        raise ValueError(
            "An unterminated Markdown code fence cannot be retained safely."
        )
    if table:
        emit_table()
    flush()
    return chunks
