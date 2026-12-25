import subprocess
import sys
from time import monotonic

import pytest

from geo.studio.article import MAX_ARTICLE_TEXT, pdf_text


def tool(program, *args):
    return [sys.executable, "-c", program, *map(str, args)]


def test_stream_preserves_unicode_and_pdf_page_separators():
    command = tool(
        "import sys; src=sys.stdin.buffer.read(); "
        "sys.stdout.buffer.write(src+b'\\x0c'+src)"
    )
    text = "自习室🙂\r\n"
    assert pdf_text(text.encode(), command) == text + "\f" + text


def test_pdf_limit_counts_scalar_characters_and_newlines_at_page_boundaries():
    char_count = MAX_ARTICLE_TEXT - 4
    command = tool(
        "import sys; sys.stdin.buffer.read(); "
        "sys.stdout.buffer.write(('界'*int(sys.argv[1])+'\\f\\f').encode())",
        char_count,
    )
    assert pdf_text(b"data", command) == "界" * char_count + "\f\f"
    with pytest.raises(ValueError, match="50 万字"):
        pdf_text(b"data", [*command[:-1], str(char_count + 1)])


def test_pdf_bounded_output_stops_child_before_it_finishes(tmp_path):
    finished = tmp_path / "marker.txt"
    command = tool(
        "import sys; from pathlib import Path; "
        "sys.stdout.buffer.write(b'Z'*3000000); "
        "sys.stdout.buffer.flush(); Path(sys.argv[1]).touch()",
        finished,
    )
    with pytest.raises(ValueError, match="50 万字"):
        pdf_text(b"x" * 2000000, command)
    assert not finished.exists()


def test_pdf_timeout_preserves_error_even_when_utf8_is_incomplete():
    command = tool(
        "import sys,time; sys.stdout.buffer.write(bytes([0xe4])); "
        "sys.stdout.buffer.flush(); time.sleep(4)"
    )
    started = monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        pdf_text(b"x" * 2000000, command, timeout=0.3)
    assert monotonic() - started < 3


def test_pdf_nonzero_exit_keeps_nonzero_status():
    with pytest.raises(subprocess.CalledProcessError) as error:
        pdf_text(b"x", tool("raise SystemExit(4)"))
    assert error.value.returncode == 4
