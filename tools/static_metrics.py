"""Métricas estáticas de mantenibilidad (ISO/IEC 25010) usando solo la librería estándar.

Uso:  python tools/static_metrics.py [--json salida.json]
Calcula por función: complejidad ciclomática aproximada, longitud, docstring;
y por proyecto: LOC, bloques `except Exception`, `pass` silenciosos, duplicación del patrón _service().
"""
import ast, json, os, sys, pathlib, collections

ROOT = pathlib.Path(__file__).resolve().parent.parent / "app"
BRANCH = (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.With, ast.IfExp, ast.comprehension, ast.Assert)


def complexity(fn):
    c = 1
    for n in ast.walk(fn):
        if isinstance(n, BRANCH):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
    return c


def main():
    files = sorted(p for p in ROOT.rglob("*.py") if p.stat().st_size > 0)
    funcs, loc, broad, silent = [], 0, [], []
    for p in files:
        src = p.read_text(encoding="utf-8")
        loc += sum(1 for l in src.splitlines() if l.strip() and not l.strip().startswith("#"))
        tree = ast.parse(src)
        rel = str(p.relative_to(ROOT.parent))
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.append({"file": rel, "name": n.name, "line": n.lineno,
                              "cc": complexity(n), "len": (n.end_lineno - n.lineno + 1),
                              "doc": ast.get_docstring(n) is not None,
                              "public": not n.name.startswith("_")})
            if isinstance(n, ast.ExceptHandler):
                is_broad = n.type is None or (isinstance(n.type, ast.Name) and n.type.id in {"Exception", "BaseException"})
                if is_broad:
                    broad.append(f"{rel}:{n.lineno}")
                    if len(n.body) == 1 and isinstance(n.body[0], ast.Pass):
                        silent.append(f"{rel}:{n.lineno}")
    pub = [f for f in funcs if f["public"]]
    res = {
        "archivos": len(files), "loc_efectivas": loc, "funciones": len(funcs),
        "cc_promedio": round(sum(f["cc"] for f in funcs) / len(funcs), 2),
        "cc_maxima": sorted(funcs, key=lambda f: -f["cc"])[:5],
        "funciones_cc_mayor_10": [f for f in funcs if f["cc"] > 10],
        "funciones_mas_de_50_lineas": [f for f in funcs if f["len"] > 50],
        "docstring_publicas_pct": round(100 * sum(f["doc"] for f in pub) / max(len(pub), 1), 1),
        "except_amplios": broad, "except_pass_silenciosos": silent,
    }
    svc = collections.Counter()
    for p in (ROOT / "api" / "v1").glob("*.py"):
        if "def _service" in p.read_text(encoding="utf-8"):
            svc["routers_con__service_duplicado"] += 1
    res.update(svc)
    out = json.dumps(res, indent=2, ensure_ascii=False)
    if "--json" in sys.argv:
        project_root = os.path.realpath(ROOT.parent)
        raw_path = sys.argv[sys.argv.index("--json") + 1]
        out_path = os.path.realpath(raw_path)
        if not out_path.startswith(project_root + os.sep):
            raise ValueError("La ruta de salida --json debe estar dentro del proyecto.")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(out)
    print(out)


if __name__ == "__main__":
    main()
