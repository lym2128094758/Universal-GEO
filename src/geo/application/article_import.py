"""Prepare submitted article bytes without retrieving remote resources."""

from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser

from geo.application.content_errors import invalid
from geo.application.content_models import ArticleImport

MAX_ARTICLE_BYTES = 1_048_576


class _HTMLText(HTMLParser):
    BLOCKS = frozenset(
        {
            "p",
            "div",
            "article",
            "section",
            "li",
            "br",
            "tr",
            "td",
            "th",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
        }
    )
    HIDDEN = frozenset({"script", "style", "template", "head"})

    def __init__(self, *, structure_tables: bool = False) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden: list[str] = []
        self.structure_tables = structure_tables
        self.table: list[list[str]] | None = None
        self.row: list[str] | None = None
        self.cell: list[str] | None = None
        self.table_header = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.hidden.append(tag)
        elif not self.hidden and self.structure_tables and tag == "table":
            if self.table is not None:
                raise invalid("Nested HTML tables require manual preprocessing.")
            self.table = []
            self.table_header = False
        elif not self.hidden and self.table is not None:
            if tag == "tr":
                self.row = []
            elif tag in {"td", "th"} and self.row is not None:
                if any(
                    key in {"rowspan", "colspan"} and value != "1"
                    for key, value in attrs
                ):
                    raise invalid(
                        "Merged HTML table cells require manual preprocessing."
                    )
                self.cell = []
                if tag == "th" and not self.table:
                    self.table_header = True
        elif (
            not self.hidden
            and self.structure_tables
            and tag in {"h1", "h2", "h3", "h4", "h5", "h6"}
        ):
            self.parts.append("\n" + "#" * int(tag[1]) + " ")
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        elif not self.hidden and self.table is not None:
            if tag in {"td", "th"} and self.row is not None and self.cell is not None:
                self.row.append(
                    " ".join("".join(self.cell).split()).replace("|", "\\|")
                )
                self.cell = None
            elif tag == "tr" and self.row:
                self.table.append(self.row)
                self.row = None
            elif tag == "table":
                if self.table:
                    width = max(map(len, self.table))
                    rows = [[*row, *([""] * (width - len(row)))] for row in self.table]
                    if not self.table_header:
                        rows.insert(0, [f"Column {i}" for i in range(1, width + 1)])
                    rows.insert(1, ["---"] * width)
                    self.parts.append(
                        "\n"
                        + "\n".join("| " + " | ".join(row) + " |" for row in rows)
                        + "\n"
                    )
                self.table = None
        elif not self.hidden and tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            if self.cell is not None:
                self.cell.append(data)
            elif self.table is None:
                self.parts.append(data)


@dataclass(frozen=True)
class PreparedArticle:
    request: ArticleImport
    content_sha256: str
    content_markdown: str


def prepare_article(
    request: ArticleImport, *, structure_tables: bool = False
) -> PreparedArticle:
    if request.parent_version_id is not None and request.article_id is None:
        raise invalid("A parent version requires an article ID.")
    try:
        raw = request.content.encode("utf-8")
    except UnicodeEncodeError:
        raise invalid("Article content must be valid UTF-8.") from None
    if len(raw) > MAX_ARTICLE_BYTES:
        raise invalid("Article exceeds the 1 MiB limit.")
    content = request.content
    if request.input_format == "html":
        parser = _HTMLText(structure_tables=structure_tables)
        parser.feed(content)
        parser.close()
        if structure_tables and parser.table is not None:
            raise invalid("Unclosed HTML table requires manual preprocessing.")
        content = "\n".join(
            line.strip() for line in "".join(parser.parts).splitlines() if line.strip()
        )
    if not content.strip() or "\x00" in request.content:
        raise invalid("Article content must contain usable text.")
    return PreparedArticle(request, sha256(raw).hexdigest(), content)
