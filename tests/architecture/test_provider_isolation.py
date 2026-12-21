import ast
from pathlib import Path


def test_vendor_sdk_imports_stay_in_infrastructure():
    root = Path(__file__).resolve().parents[2] / "src/geo"
    forbidden = {
        "openai",
        "httpx",
        "anthropic",
        "transformers",
        "onnxruntime",
        "tokenizers",
    }
    for layer in ("domain", "application", "decision", "generation", "verification"):
        for path in (root / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    modules = [item.name for item in node.names]
                elif isinstance(node, ast.ImportFrom):
                    modules = [node.module or ""]
                else:
                    continue
                assert not forbidden.intersection(
                    name.split(".")[0] for name in modules
                ), path
