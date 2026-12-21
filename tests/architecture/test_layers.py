import ast
from pathlib import Path


def test_domain_only_imports_standard_library_or_domain() -> None:
    import sys

    root = Path(__file__).resolve().parents[2] / "src/geo/domain"
    for source in root.rglob("*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                if node.level:
                    assert node.level == 1
                    continue
                modules = [node.module or ""]
            elif isinstance(node, ast.Import):
                modules = [name.name for name in node.names]
            else:
                continue
            for name in modules:
                assert name.split(".")[0] in sys.stdlib_module_names or (
                    name == "geo.domain" or name.startswith("geo.domain.")
                ), (source, name)
