"""A test that only says pass is green whatever breaks."""

import ast
import pathlib


def test_every_test_does_something():
    empty = []
    for path in sorted(pathlib.Path(__file__).parent.glob("test_*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                body = [n for n in node.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
                if all(isinstance(n, ast.Pass) for n in body):
                    empty.append(f"{path.name}: {node.name}")
    assert not empty
