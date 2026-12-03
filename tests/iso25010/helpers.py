"""Utilidades compartidas por la suite ISO/IEC 25010."""
import ast
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "app"


def defect(defect_id: str, severity: str):
    """Marca una prueba que describe el comportamiento CORRECTO esperado y que HOY falla
    por un defecto conocido (hallazgo del análisis). xfail = defecto confirmado.
    Si el defecto se corrige, la prueba pasa a XPASS: retirar el marcador."""
    return pytest.mark.xfail(reason=f"{defect_id} [{severity}]", strict=False)


def py_files(base: pathlib.Path = APP):
    return sorted(p for p in base.rglob("*.py") if p.stat().st_size > 0)


_BRANCH = (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With, ast.IfExp, ast.comprehension, ast.Assert)


def complexity(fn) -> int:
    c = 1
    for n in ast.walk(fn):
        if isinstance(n, _BRANCH):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
    return c


def functions(path: pathlib.Path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
