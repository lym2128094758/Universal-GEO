"""Source-addressable document blocks. Normalization never changes source offsets."""

import re
from dataclasses import dataclass, field
from hashlib import sha256
from html.parser import HTMLParser
from typing import ClassVar
from unicodedata import normalize
from uuid import UUID, uuid5

from geo.document_processing.paste_structure import classify

LEGACY_PARSER_VERSION = "wp08-ir-1"
PARSER_VERSION = "wp08-ir-2"
PASTE_PARSER_VERSION = "wp08-ir-3"
SUPPORTED_PARSER_VERSIONS = (
    LEGACY_PARSER_VERSION,
    PARSER_VERSION,
    PASTE_PARSER_VERSION,
)
HEAD = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*\s*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
LIST = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
PIPE = re.compile(r"(?<!\\)\|")
FAQ = re.compile(r"常见问题|^faq\b|[？?]$", re.IGNORECASE)


@dataclass(frozen=True)
class Block:
    block_id: UUID
    parent_block_id: UUID | None
    block_type: str
    block_index: int
    heading_level: int | None
    heading_path: tuple[str, ...]
    original_text: str | None
    normalized_text: str
    source_start: int | None
    source_end: int | None
    source_byte_start: int | None
    source_byte_end: int | None
    content_sha256: str | None
    position_status: str
    frozen_status: str = "EDITABLE"
    attributes: dict = field(default_factory=dict)


@dataclass(frozen=True)
class DocumentIR:
    article_version_id: UUID
    tenant_id: UUID
    source_uri: str
    content_sha256: str
    input_format: str
    parser_version: str
    blocks: tuple[Block, ...]
    warnings: tuple[str, ...]


class _Builder:
    def __init__(self, source: str, version: UUID, parser_version: str) -> None:
        self.source = source
        self.version = version
        self.parser_version = parser_version
        self.offsets = [0]
        for char in source:
            self.offsets.append(self.offsets[-1] + len(char.encode()))
        self.blocks: list[Block] = []
        self.headings: list[tuple[int, str, UUID]] = []
        self.warnings: list[str] = []

    def add(
        self,
        kind: str,
        value: str,
        start: int | None,
        end: int | None,
        *,
        level: int | None = None,
        parent: UUID | None = None,
        attrs: dict | None = None,
    ) -> UUID:
        idx = len(self.blocks)
        identifier = uuid5(
            self.version, f"{self.parser_version}:{idx}:{kind}:{start}:{end}"
        )
        visible = normalize("NFC", value).strip()
        if level is not None:
            self.headings = [entry for entry in self.headings if entry[0] < level]
        if parent is None and self.headings:
            parent = self.headings[-1][2]
        if level is not None:
            self.headings.append((level, visible, identifier))
        original = (
            self.source[start:end] if start is not None and end is not None else None
        )
        self.blocks.append(
            Block(
                identifier,
                parent,
                kind,
                idx,
                level,
                tuple(entry[1] for entry in self.headings),
                original,
                visible,
                start,
                end,
                self.offsets[start] if start is not None else None,
                self.offsets[end] if end is not None else None,
                sha256(original.encode()).hexdigest() if original is not None else None,
                "EXACT" if original is not None else "UNKNOWN",
                "EDITABLE" if original is not None else "UNSAFE_POSITION",
                attrs or {},
            )
        )
        return identifier


def _split_cells(line: str) -> list[str]:
    cells = PIPE.split(line.strip().strip("|"))
    return [cell.strip().replace(r"\|", "|") for cell in cells]


def _separator(line: str) -> bool:
    cells = _split_cells(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _cell_spans(line: str) -> list[tuple[int, int]] | None:
    """Split on structural pipes, preserving whitespace and zero-width cells."""
    line = line.rstrip("\r\n")
    code_width = 0
    escape_count = 0
    pipes = []
    for token in re.finditer(r"`+|\x5c+|[|]|[^\x5c|`]+", line):
        symbol = token[0][0]
        escaped = escape_count % 2 != 0
        escape_count = len(token[0]) if symbol == chr(92) else 0
        if symbol == "`" and (code_width or not escaped):
            width = len(token[0])
            code_width = (
                width if not code_width else 0 if code_width == width else code_width
            )
        elif symbol == "|" and not code_width and not escaped:
            pipes.append(token.start())
    if code_width or not pipes:
        return None
    points = [-1, *pipes, len(line)]
    spans = list(zip((x + 1 for x in points[:-1]), points[1:], strict=True))
    if not line[: pipes[0]].strip():
        spans.pop(0)
    if not line[pipes[-1] + 1 :].strip():
        spans.pop()
    return spans


def _text_blocks(builder: _Builder, *, markdown: bool) -> None:
    # Only CRLF, CR and LF delimit source lines; offsets remain in original Unicode scalars.
    matches = list(re.finditer(r"[^\r\n]*(?:\r\n|\r|\n|$)", builder.source))
    lines = [item for item in matches if item.end() > item.start()]
    i = 0
    paste = builder.parser_version == PASTE_PARSER_VERSION
    rendered = [m.group().rstrip("\r\n") for m in lines] if paste else []
    first_content = next((i for i, line in enumerate(rendered) if line.strip()), -1)
    while i < len(lines):
        line = lines[i].group().rstrip("\r\n")
        if not line.strip():
            i += 1
            continue
        start = lines[i].start()
        end = start + len(line)
        head = HEAD.match(line) if markdown else None
        fence = FENCE.match(line) if markdown else None
        if head:
            level = len(head[1])
            builder.add(
                "FAQ"
                if not paste and FAQ.search(head[2])
                else "TITLE"
                if level == 1
                else "HEADING",
                head[2],
                start,
                end,
                level=level,
            )
        elif fence:
            label = fence[1]
            j = i + 1
            while j < len(lines) and not re.fullmatch(
                r" {0,3}" + label[0] + "{" + str(len(label)) + r",}\s*",
                lines[j].group(),
            ):
                j += 1
            if j == len(lines):
                builder.warnings.append("UNCLOSED_MARKDOWN_FENCE")
            i = min(j, len(lines) - 1)
            end = lines[i].end()
            builder.add("CODE", builder.source[start:end], start, end)
        elif (
            markdown
            and "|" in line
            and i + 1 < len(lines)
            and _separator(lines[i + 1].group())
        ):
            last = i + 2
            while (
                last < len(lines)
                and "|" in lines[last].group()
                and not FENCE.match(lines[last].group())
            ):
                last += 1
            row_indices = [i, *range(i + 2, last)]
            expected = len(_split_cells(lines[i + 1].group()))
            end = lines[last - 1].end()
            table = builder.add("TABLE", builder.source[start:end], start, end)
            for row_index, index in enumerate(row_indices):
                current = lines[index].group()
                spans = (
                    _cell_spans(current)
                    if builder.parser_version != LEGACY_PARSER_VERSION
                    else None
                )
                safe = spans is not None and len(spans) == expected
                if not safe and builder.parser_version != LEGACY_PARSER_VERSION:
                    builder.warnings.append("MARKDOWN_CELL_POSITION_UNKNOWN")
                cells = (
                    [current[a:b].strip().replace(r"\|", "|") for a, b in spans]
                    if safe
                    else _split_cells(current)
                )
                row = builder.add(
                    "TABLE_ROW",
                    " | ".join(cells),
                    lines[index].start(),
                    lines[index].end(),
                    parent=table,
                    attrs={"row": row_index},
                )
                for col, value in enumerate(cells):
                    builder.add(
                        "TABLE_CELL",
                        value,
                        lines[index].start() + spans[col][0] if safe else None,
                        lines[index].start() + spans[col][1] if safe else None,
                        parent=row,
                        attrs={"column": col, "header": row_index == 0},
                    )
            i = last - 1
        elif markdown and LIST.match(line):
            j = i + 1
            while j < len(lines) and LIST.match(lines[j].group()):
                j += 1
            end = lines[j - 1].end()
            parent = builder.add("LIST", builder.source[start:end], start, end)
            for item in lines[i:j]:
                builder.add(
                    "LIST_ITEM",
                    LIST.sub("", item.group(), count=1),
                    item.start(),
                    item.end(),
                    parent=parent,
                )
            i = j - 1
        elif markdown and line.lstrip().startswith(">"):
            builder.add("QUOTE", line.lstrip()[1:], start, end)
        elif markdown and (
            image := re.fullmatch(r"!\[([^]]*)\]\(([^)]+)\)", line.strip())
        ):
            builder.add("IMAGE_CAPTION", image[1], start, end, attrs={"src": image[2]})
        elif markdown and re.match(r"^\[[^]]+\]:\s*\S", line):
            builder.add("REFERENCE", line, start, end)
        else:
            hint = (
                classify(
                    rendered,
                    i,
                    first_content=first_content,
                    main_seen=bool(builder.headings),
                    markdown=markdown,
                )
                if paste
                else None
            )
            if hint is None:
                builder.add("PARAGRAPH", line, start, end)
            else:
                attrs = {"structure_role": hint.role}
                if hint.url:
                    attrs["src"] = hint.url
                builder.add(
                    hint.kind, hint.visible, start, end, level=hint.level, attrs=attrs
                )
        i += 1


@dataclass
class _Node:
    tag: str
    start: int
    end: int | None = None
    attrs: dict = field(default_factory=dict)
    items: list = field(default_factory=list)


class _HTMLBlocks(HTMLParser):
    TYPES: ClassVar[dict[str, str]] = {
        "title": "TITLE",
        "p": "PARAGRAPH",
        "li": "LIST_ITEM",
        "ul": "LIST",
        "ol": "LIST",
        "table": "TABLE",
        "tr": "TABLE_ROW",
        "td": "TABLE_CELL",
        "th": "TABLE_CELL",
        "blockquote": "QUOTE",
        "pre": "CODE",
        "figcaption": "IMAGE_CAPTION",
        "a": "REFERENCE",
        "img": "IMAGE_CAPTION",
    }
    HIDDEN = frozenset({"script", "style", "template", "noscript", "nav", "footer"})
    VOID = frozenset(
        {
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        }
    )

    def __init__(self, builder: _Builder) -> None:
        super().__init__(convert_charrefs=True)
        self.builder = builder
        self.lines = [0, *(match.end() for match in re.finditer("\n", builder.source))]
        self.root = _Node("", 0)
        self.stack = [self.root]

    def _offset(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag, self._offset(), attrs=dict(attrs))
        self.stack[-1].items.append(node)
        if tag in self.VOID:
            node.end = node.start + len(self.get_starttag_text() or "")
        else:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag, self._offset(), attrs=dict(attrs))
        node.end = node.start + len(self.get_starttag_text() or "")
        self.stack[-1].items.append(node)

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                pos = self._offset()
                close = self.builder.source.find(">", pos)
                if close >= pos:
                    self.stack[i].end = close + 1
                del self.stack[i:]
                return

    def handle_data(self, data: str) -> None:
        self.stack[-1].items.append(data)

    def text_for(self, node: _Node) -> str:
        if node.tag in self.HIDDEN:
            return ""
        if node.tag == "img":
            return node.attrs.get("alt") or ""
        separator = " " if node.tag in {"tr", "table", "ul", "ol"} else ""
        return separator.join(
            self.text_for(item) if isinstance(item, _Node) else item
            for item in node.items
        )

    def emit(self, node: _Node, parent: UUID | None = None) -> None:
        if node.tag in self.HIDDEN:
            return
        level = int(node.tag[1]) if re.fullmatch(r"h[1-6]", node.tag) else None
        kind = self.TYPES.get(node.tag)
        value = self.text_for(node)
        if level is not None:
            kind = (
                "FAQ"
                if FAQ.search(value.strip())
                else "TITLE"
                if level == 1
                else "HEADING"
            )
        if kind:
            attrs = {
                key: node.attrs[key]
                for key in ("rowspan", "colspan", "scope", "href", "src")
                if key in node.attrs
            }
            if kind == "TABLE_CELL":
                attrs["header"] = node.tag == "th"
            if node.end is None:
                self.builder.warnings.append("HTML_NODE_POSITION_UNKNOWN")
            parent = self.builder.add(
                kind,
                value,
                node.start if node.end is not None else None,
                node.end,
                level=level,
                parent=parent,
                attrs=attrs,
            )
        for item in node.items:
            if isinstance(item, _Node):
                self.emit(item, parent)
            elif kind is None and item.strip() and parent is None:
                self.builder.add("PARAGRAPH", item, None, None)


def parse_document(
    raw: bytes,
    input_format: str,
    *,
    version_id: UUID,
    tenant_id: UUID,
    source_uri: str,
    parser_version: str = PARSER_VERSION,
) -> DocumentIR:
    source = raw.decode("utf-8")
    if parser_version not in SUPPORTED_PARSER_VERSIONS:
        raise ValueError("Unsupported parser version.")
    builder = _Builder(source, version_id, parser_version)
    if input_format == "html":
        parser = _HTMLBlocks(builder)
        parser.feed(source)
        parser.close()
        parser.emit(parser.root)
    elif input_format in {"text", "markdown"}:
        _text_blocks(builder, markdown=input_format == "markdown")
    else:
        raise ValueError("Unsupported document format.")
    return DocumentIR(
        version_id,
        tenant_id,
        source_uri,
        sha256(raw).hexdigest(),
        input_format,
        parser_version,
        tuple(builder.blocks),
        tuple(sorted(set(builder.warnings))),
    )
