#!/usr/bin/env python3
"""Extract every Markdown table in an experiment log into CSV files, so plots and tables read data, not prose.

Standard library only.
Usage: python3 log_tables_to_csv.py inputs/experimental_log.md --out paper-work/data
Writes table_1.csv, table_2.csv, ... (named after the nearest heading when there is one) and prints each file's columns.
Cells keep their text exactly as written ("<0.001", "+0.01"); convert in the plotting script.
"""
import argparse
import csv
import os
import re


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "table"


# GitHub tables allow one or more dashes per cell: |-|-|, |:-:|--| and |---|---| are all separator rows
SEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")


def is_sep(line):
    """A separator row needs a pipe, so a bare '---' rule or a '-' list marker is not one."""
    return "|" in line and bool(SEP.match(line))


def cells(row):
    """Split a Markdown table row on unescaped pipes; keep empty cells, drop only the edge pipes."""
    r = row.strip()
    if r.startswith("|"):
        r = r[1:]
    if r.endswith("|") and not r.endswith("\\|"):
        r = r[:-1]
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", r)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--out", default="paper-work/data")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    lines = open(a.log, encoding="utf-8").read().splitlines()
    heading, table, n, names = "", [], 0, set()

    def flush():
        nonlocal table, n
        # a table always opens with a header row and then its separator row; a later all-dash row is data
        rows = table[:1] + table[2:]
        if len(rows) >= 2:
            n += 1
            name = slug(heading) if heading else "table"
            base, k = name, 2
            while name in names:
                name, k = f"{base}_{k}", k + 1
            names.add(name)
            path = os.path.join(a.out, f"{name}.csv")
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                for r in rows:
                    w.writerow(cells(r))
            print(f"{path}: {cells(rows[0])} ({len(rows) - 1} rows)")
        table = []

    for i, line in enumerate(lines):
        in_table = bool(table) and "|" in line and line.strip()
        # a table starts at a header row followed by a separator row (leading pipe optional)
        starts = "|" in line and i + 1 < len(lines) and is_sep(lines[i + 1]) and not is_sep(line)
        if in_table or starts:
            table.append(line)
            continue
        if table:
            flush()
        m = re.match(r"#+\s+(.*)", line)
        if m:
            heading = m.group(1)
    if table:
        flush()
    if n == 0:
        print("No Markdown tables found.")


if __name__ == "__main__":
    main()
