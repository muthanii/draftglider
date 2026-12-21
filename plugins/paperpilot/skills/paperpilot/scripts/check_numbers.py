#!/usr/bin/env python3
"""Check that every number in a LaTeX paper appears in the author's materials.

Standard library only. Extracts numbers from the .tex body (text, tables, captions), ignoring
LaTeX commands, labels, refs, citations, comments, years in citations, and section numbering.
Looks each one up in the source files (experimental log, CSVs, idea notes), allowing the same
value written with different precision (15.68 vs 15.7, 5e-4 vs 0.0005) or percent formatting.
A number written with an explicit sign ("-16.21", "+9.1") must match a source value with the
same sign; an unsigned number in prose ("a 3.3% reduction") may match either sign.

Files pulled in with \\input or \\include are checked too. CSV and TSV sources are read cell by
cell, so "11,12" is two values. A decimal point is "."; "1,234" is read as 1234; 1e-3 is kept.

Usage:
  python3 check_numbers.py paper.tex inputs/experimental_log.md inputs/idea.md data/*.csv
  python3 check_numbers.py paper.tex inputs/ --ignore 1 2 3   # small integers often are counts in prose

Exit code 1 if any number is unmatched, 2 if the paper itself cannot be read. Unmatched numbers are not always errors (a derived
percentage, a count of sections), but each one needs a derivation from the sources or a fix.
"""
import argparse
import csv
import os
import re
import sys

NUM = re.compile(r"(?<![\w.,])[-+−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.]\d)(?![\w])")
INCLUDE = re.compile(r"(?<!\\)\\(?:input|include)\s*\{([^}]+)\}")


def expand_includes(path, seen=None):
    """Return the .tex text with \\input/\\include files inlined (relative to the including file)."""
    seen = set() if seen is None else seen
    real = os.path.realpath(path)
    if real in seen:
        return ""
    seen.add(real)
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        print(f"  ! included file not found: {path}", file=sys.stderr)
        return ""
    text = re.sub(r"(?<!\\)%.*", "", text)
    base = os.path.dirname(path)

    def sub(m):
        name = m.group(1).strip()
        cand = os.path.join(base, name)
        if not os.path.exists(cand) and not cand.endswith(".tex"):
            cand += ".tex"
        return "\n" + expand_includes(cand, seen) + "\n"
    return INCLUDE.sub(sub, text)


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
        s = m.group(0).replace("−", "-").replace(",", "")
        try:
            out.append((m.group(0), float(s)))
        except ValueError:
            pass
    return out


def tolerance(s):
    """Half a unit in the last written place, scaled by any exponent: 15.7 -> 0.05, 5e-4 -> 0.00005."""
    parts = re.split(r"[eE]", s.replace(",", ""))
    mant = parts[0]
    exp = int(parts[1]) if len(parts) > 1 else 0
    dec = len(mant.split(".")[1]) if "." in mant else 0
    return 0.5 * 10 ** (exp - dec) + 1e-12 * 10 ** exp


def explicit_sign(raw):
    return raw.lstrip()[:1] in ("-", "+", "\u2212")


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
            if f.endswith((".csv", ".tsv")):
                with open(f, encoding="utf-8", errors="replace", newline="") as fh:
                    for row in csv.reader(fh, delimiter="\t" if f.endswith(".tsv") else ","):
                        src_text += "\n" + "\n".join(row)
            elif f.endswith((".md", ".txt", ".json", ".tex", ".log", ".yaml", ".yml")):
                src_text += "\n" + open(f, encoding="utf-8", errors="replace").read()
    src = [v for _, v in values(src_text.replace("−", "-"))]

    def found(raw, v):
        tol = tolerance(raw)
        signed = explicit_sign(raw)
        for x in src:
            if abs(abs(x) - abs(v)) <= tol and (not signed or v == 0 or (x < 0) == (v < 0)):
                return True
        return False

    try:
        with open(a.tex, encoding="utf-8", errors="replace") as fh:
            fh.read(1)
    except OSError as e:
        print(f"Cannot read the paper {a.tex}: {e.strerror or e}. Nothing was checked.", file=sys.stderr)
        return 2
    tex = strip_tex(expand_includes(a.tex))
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
