#!/usr/bin/env python3
"""Phase 0 check: what this machine can do for PaperPilot, and the fallback for each gap.

Standard library only. Prints a table and writes paper-work/toolchain.json.
Usage: python3 check_toolchain.py [--out paper-work]
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import urllib.request


def can_import(m):
    return importlib.util.find_spec(m) is not None


def reach(url, accept=None):
    try:
        hdr = {"User-Agent": "paperpilot-toolchain-check"}
        if accept:
            hdr["Accept"] = accept
        req = urllib.request.Request(url, headers=hdr)
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status
    except Exception as e:  # noqa: BLE001
        return getattr(e, "code", None) or type(e).__name__


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="paper-work")
    a = ap.parse_args()
    latex = next((t for t in ("latexmk", "tectonic", "pdflatex") if shutil.which(t)), None)
    checks = {
        "latex": (latex, "Install TeX Live or MiKTeX (latexmk + pdflatex), or tectonic. Without it: write paper.tex, "
                         "say it was not compiled, and ask the author to compile or use Overleaf."),
        "bibtex/biber": (shutil.which("bibtex") or shutil.which("biber"), "Comes with TeX Live/MiKTeX."),
        "python matplotlib": (can_import("matplotlib"), "pip install matplotlib. Without it: draw plots with pgfplots "
                                                        "in LaTeX from the same data, or ask the author."),
        "python numpy": (can_import("numpy"), "pip install numpy (optional)."),
        "graphviz dot": (shutil.which("dot"), "Optional. Use TikZ for diagrams instead."),
        "Crossref API": (reach("https://api.crossref.org/works?rows=1") == 200, "Needed for Phase 3. If blocked, verify "
                                                                              "each reference by its DOI page in a browser."),
        "OpenAlex API": (reach("https://api.openalex.org/works?per-page=1") == 200, "Second source for abstracts."),
        "Semantic Scholar API": (reach("https://api.semanticscholar.org/graph/v1/paper/search?query=a&limit=1"),
                                 "Optional. Rate-limited without a key (HTTP 429); set S2_API_KEY."),
        "doi.org BibTeX": (reach("https://doi.org/10.1109/robot.2001.932525", "application/x-bibtex") == 200, "Needed for refs.bib."),
    }
    if latex:
        try:
            v = subprocess.run([latex, "--version"], capture_output=True, text=True, timeout=20).stdout.splitlines()[0]
            checks["latex"] = (v, checks["latex"][1])
        except Exception:  # noqa: BLE001
            pass
    result = {}
    for name, (val, fix) in checks.items():
        ok = bool(val) and val != 429 and not (isinstance(val, str) and val.endswith("Error"))
        result[name] = {"ok": ok, "value": str(val), "fallback": None if ok else fix}
        print(f"{'OK ' if ok else 'NO '} {name:22s} {str(val)[:40]:40s} {'' if ok else '-> ' + fix}")
    os.makedirs(a.out, exist_ok=True)
    json.dump(result, open(os.path.join(a.out, "toolchain.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
