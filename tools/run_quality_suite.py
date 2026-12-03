"""Ejecuta TODA la batería de calidad ISO/IEC 25010 y genera reports/resumen_iso25010.md

Uso (desde la raíz del backend, con el entorno virtual activo):
    pip install -r requirements-dev.txt
    python tools/run_quality_suite.py

Pasos: pytest (+cobertura) · métricas estáticas · bandit (SAST) · pip-audit (CVE de dependencias, requiere internet).
Convención: una prueba marcada xfail = DEFECTO CONFIRMADO (describe el comportamiento correcto aún no implementado).
"""
import datetime
import json
import pathlib
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
REP.mkdir(exist_ok=True)
NOMBRES = {"01": "Adecuación Funcional", "02": "Eficiencia de Desempeño", "03": "Compatibilidad",
           "04": "Usabilidad", "05": "Fiabilidad", "06": "Seguridad", "07": "Mantenibilidad", "08": "Portabilidad"}


def run(cmd, label):
    print(f"\n=== {label} ===\n$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=ROOT).returncode


def has_module(name):
    return subprocess.run([sys.executable, "-c", f"import {name}"], cwd=ROOT, capture_output=True).returncode == 0


def main():
    cov = ["--cov=app", "--cov-report=xml:coverage.xml", "--cov-report=term-missing:skip-covered"] if has_module("pytest_cov") else []
    rc = run([sys.executable, "-m", "pytest", "tests", "-q", "-s", f"--junitxml={REP / 'junit.xml'}", *cov], "PYTEST")
    run([sys.executable, "tools/static_metrics.py", "--json", str(REP / "static_metrics.json")], "MÉTRICAS ESTÁTICAS")
    if shutil.which("bandit") or has_module("bandit"):
        run([sys.executable, "-m", "bandit", "-r", "app", "-f", "json", "-o", str(REP / "bandit.json"), "-q"], "BANDIT (SAST)")
    else:
        print("bandit no instalado: omitido")
    if shutil.which("pip-audit"):
        run(["pip-audit", "-r", "requirements.txt", "-f", "json", "-o", str(REP / "pip_audit.json")], "PIP-AUDIT (CVE)")
    else:
        print("pip-audit no instalado: omitido")

    tabla = {k: dict(total=0, ok=0, defectos=[], fallos=[]) for k in NOMBRES}
    for tc in ET.parse(REP / "junit.xml").getroot().iter("testcase"):
        m = re.search(r"test_iso(\d\d)", tc.get("classname", "") + tc.get("file", ""))
        if not m:
            continue
        fila, nombre = tabla[m.group(1)], tc.get("name")
        fila["total"] += 1
        sk, fl = tc.find("skipped"), (tc.find("failure") if tc.find("failure") is not None else tc.find("error"))
        if fl is not None:
            fila["fallos"].append(nombre)
        elif sk is not None and "xfail" in (sk.get("type", "") + sk.get("message", "")).lower():
            fila["defectos"].append(f"{nombre}: {sk.get('message', '').replace('xfail', '').strip()}")
        elif sk is None:
            fila["ok"] += 1

    L = [f"# Resumen de calidad ISO/IEC 25010 — FundApp API\n", f"Generado: {datetime.datetime.now():%Y-%m-%d %H:%M}\n",
         "| Característica | Pruebas | Aprobadas | Defectos confirmados | Fallos inesperados |", "|---|---|---|---|---|"]
    for k, n in NOMBRES.items():
        f = tabla[k]
        L.append(f"| {n} | {f['total']} | {f['ok']} | {len(f['defectos'])} | {len(f['fallos'])} |")
    L += ["", "## Defectos confirmados"] + [f"- [{NOMBRES[k]}] {d}" for k, f in tabla.items() for d in f["defectos"]]
    L += ["", "## Fallos inesperados (revisar: pueden ser errores de entorno o regresiones)"]
    L += [f"- [{NOMBRES[k]}] {x}" for k, f in tabla.items() for x in f["fallos"]] or ["- Ninguno"]
    (REP / "resumen_iso25010.md").write_text("\n".join(L), encoding="utf-8")
    print("\n" + "\n".join(L[:12]) + f"\n\nResumen completo: {REP / 'resumen_iso25010.md'}")
    sys.exit(1 if any(f["fallos"] for f in tabla.values()) else 0)


if __name__ == "__main__":
    main()
