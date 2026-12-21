"""Source selection and bounded local input for the trusted batch runner."""

from collections.abc import Iterator
from pathlib import Path

from geo.application.article_import import MAX_ARTICLE_BYTES
from geo.application.content_errors import invalid
from geo.application.content_models import InputFormat

FORMATS: dict[str, InputFormat] = {
    ".txt": "text",
    ".md": "markdown",
    ".markdown": "markdown",
    ".html": "html",
    ".htm": "html",
}


def batch_files(root: Path, directory: Path) -> Iterator[Path]:
    root = root.resolve()
    directory = directory.resolve()
    if not directory.is_relative_to(root) or not directory.is_dir():
        raise invalid("Batch directory is outside the configured local input root.")
    paths = sorted(
        path
        for path in directory.iterdir()
        if path.suffix.casefold() in FORMATS
        and not path.is_symlink()
        and path.is_file()
        and path.resolve().is_relative_to(root)
    )
    if len(paths) > 100:
        raise invalid("Batch input is limited to 100 supported files.")
    return iter(paths)


def read_file(path: Path) -> tuple[InputFormat, str]:
    with path.open("rb") as file:
        data = file.read(MAX_ARTICLE_BYTES + 1)
    if len(data) > MAX_ARTICLE_BYTES:
        raise invalid("Local input exceeds the article size limit.")
    return FORMATS[path.suffix.casefold()], data.decode("utf-8")
