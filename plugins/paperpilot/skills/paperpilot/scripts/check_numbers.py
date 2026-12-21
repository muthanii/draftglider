#!/usr/bin/env python3
"""Check that every number in a LaTeX paper appears in the author's materials.

Standard library only. Extracts numbers from the .tex body (text, tables, captions), ignoring
LaTeX commands, labels, refs, citations, comments, years in citations, and section numbering.
Looks each one up in the source files (experimental log, CSVs, idea notes), allowing the same
value written with different precision (15.68 vs 15.7) and sign or percent formatting.

Usage:
  python3 check_numbers.py paper.tex inputs/experimental_log.md inputs/idea.md data/*.csv
  python3 check_numbers.py paper.tex inputs/ --ignore 1 2 3   # small integers often are counts in prose

Exit code 1 if any number is unmatched. Unmatched numbers are not always errors (a derived
percentage, a count of sections), but each one needs a derivation from the sources or a fix.
"""
import argparse
import os
import re
import sys

NUM = re.compile(r"(?<![\w.])[-+−]?\d+(?:[.,]\d+)?(?![\w])")


def strip_tex(t):
    t = re.sub(r"(?<!\\)%.*", "", t)
    t = t.split("\\begin{document}", 1)[-1]
    t = re.sub(r"\\(cite\w*|ref|eqref|cref|Cref|label|includegraphics|url|href|bibliography\w*|input|include|usepackage|documentclass)\*?(\[[^\]]*\])*\{[^}]*\}", " ", t)
    t = re.sub(r"\\(setlength|hspace|vspace|addtolength)\{[^}]*\}\{[^}]*\}", " ", t)
    t = re.sub(r"\\begin\{(tabular\*?|tabularx)\}(\{[^}]*\})+", " ", t)
    t = re.sub(r"\[(t|b|h|p|ht|htbp|!htbp|H)\]", " ", t)
    t = re.sub(r"\\[A-Za-z]+\d*", " ", t)  # commands like \vspace2
    return t.replace("−", "-").replace("$", " ")


def values(text):
    out = []
    for m in NUM.finditer(text):
        s = m.group(0).replace("−", "-").replace(",", "") if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})+", m.group(0)) else m.group(0).replace("−", "-").replace(",", ".")
        try:
            out.append((m.group(0), float(s)))
        except ValueError:
            pass
    return out


def decimals(s):
    s = s.replace(",", ".")
    return len(s.split(".")[1]) if "." in s else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tex")
    ap.add_argument("sources", nargs="+", help="files or folders with the author's materials")
    ap.add_argument("--ignore", nargs="*", type=float, default=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    a = ap.parse_args()

    src_text = ""
    for p in a.sources:
        files = [os.path.join(r, f) for r, _, fs in os.walk(p) for f in fs] if os.path.isdir(p) else [p]
        for f in files:
            if f.endswith((".md", ".txt", ".csv", ".tsv", ".json", ".tex", ".log", ".yaml", ".yml")):
                src_text += "\n" + open(f, encoding="utf-8", errors="replace").read()
    src = [v for _, v in values(src_text.replace("−", "-"))]
    srcset = set(src)

    def found(raw, v):
        if v in srcset or -v in srcset:
            return True
        d = decimals(raw)
        tol = 0.5 * 10 ** (-d) + 1e-12
        return any(abs(abs(x) - abs(v)) <= tol for x in src)

    tex = strip_tex(open(a.tex, encoding="utf-8").read())
    bad = []
    for line_no, line in enumerate(tex.splitlines(), 1):
        for raw, v in values(line):
            if abs(v) in a.ignore or (1900 <= v <= 2100 and float(v).is_integer()):
                continue
            if not found(raw, v):
                bad.append((raw, line.strip()[:110]))
    if not bad:
        print("All numbers in the paper match the sources.")
        return 0
    print(f"{len(bad)} number(s) not found in the sources. Derive each from the sources or fix it:")
    for raw, ctx in bad:
        print(f"  {raw:>10}  | {ctx}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
