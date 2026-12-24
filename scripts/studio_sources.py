"""Build a local, read-only concordance for project acceptance and freeze documents."""

import csv
import re
from hashlib import sha256
from pathlib import Path


def collect(out: Path):
    projects = Path("D:/gpt/outputs")
    roots = [
        Path("docs"),
        Path("E:/RAG"),
        Path("E:/GEO_Archive/02_历史验收报告"),
        Path("E:/GEO_Archive/03_研究成果与修订"),
        Path.home() / "OneDrive/Desktop/GEO_Gemini调研资料/16_第十四阶段研究任务",
    ]
    roots.extend(
        d
        for d in projects.iterdir()
        if d.is_dir()
        and re.match("通用GEO_WP|GEO-(EXEC|EXP|PLAN|VERIFY|MODEL)", d.name)
    )
    with (out / "研究与验收索引.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as dest:
        w = csv.writer(dest)
        w.writerow(["来源", "字数", "SHA256", "章节数", "约束条目", "涉及阶段", "首节"])
        for folder in roots:
            for path in sorted(folder.rglob("*")):
                if (
                    path.suffix.lower() not in (".md", ".txt")
                    or "真实文章测试" in path.parts
                    or not path.is_file()
                ):
                    continue
                if (
                    folder.parent == projects
                    and len(path.relative_to(folder).parts) > 2
                    and not re.search("报告|验收|总结|结论|复核", path.name)
                ):
                    continue
                raw = path.read_bytes()
                text = raw.decode("utf-8-sig", errors="replace")
                headings = re.findall("^#+ (.+)", text, re.MULTILINE)
                w.writerow(
                    [
                        path.as_posix(),
                        len(text),
                        sha256(raw).hexdigest(),
                        len(headings),
                        len(re.findall("禁止|必须|不得|冻结|隔离|未通过", text)),
                        ",".join(
                            sorted(
                                set(
                                    re.findall(
                                        r"WP\d\d[A-Z]?|GEO-(?:EXEC|EXP|PLAN|VERIFY|MODEL)-\d+",
                                        text,
                                    )
                                )
                            )
                        ),
                        headings[0][:100]
                        if headings and folder.parent != projects
                        else "",
                    ]
                )


if __name__ == "__main__":
    import sys

    collect(Path(sys.argv[1]))
