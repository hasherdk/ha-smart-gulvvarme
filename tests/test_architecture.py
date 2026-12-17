"""The bundled client must remain independently installable."""

import ast
import sys
from pathlib import Path


def test_client_imports_only_its_dependencies() -> None:
    client = (
        Path(__file__).resolve().parents[1] / "custom_components/smart_gulvvarme/client"
    )
    allowed = sys.stdlib_module_names | {"aiohttp"}
    for path in client.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.partition(".")[0] in allowed, (path, node.lineno)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    assert node.level <= len(path.relative_to(client).parts), (
                        path,
                        node.lineno,
                    )
                else:
                    assert node.module and node.module.partition(".")[0] in allowed, (
                        path,
                        node.lineno,
                    )
