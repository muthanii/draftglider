#!/usr/bin/env python3
"""Verify citation candidates against scholarly databases and build the reference pool.

Standard library only. Sources, in order: Crossref, OpenAlex, Semantic Scholar.
Semantic Scholar is optional (it rate-limits without a key; set S2_API_KEY to use it reliably).

Input: a JSON file, a list of candidates:
  [{"title": "...", "year": 2013, "author": "Galceran", "cluster": "intro",
    "hint": "survey of coverage planning", "doi": "10.xxxx/...",
    "abstract": "...", "abstract_url": "https://...",   # only if you read it on the publisher page
    "confirmed": true}]                                  # only after checking a REVIEW match yourself
  Only "title" (or "doi") is required. Take titles and DOIs from search results, never from memory.

Output (in --out, default paper-work/):
  citation_map.json   verified entries keyed by BibTeX key
  refs.bib            BibTeX from the DOI registry (doi.org content negotiation)
  rejected.json       candidates that failed, with the reason

A candidate is accepted only if a database record matches its title (similarity >= --min-sim,
default 0.70, exact year adds a bonus), matches the given first-author surname if one is given,
has a DOI or other id, has an abstract (from a database, or from the candidate's own "abstract"
with an "abstract_url"), and is dated before --cutoff (YYYY-MM-DD).
A match below --sure (default 0.90) is a different paper surprisingly often: it goes to
review.json instead, with the record found. Check it, then add "confirmed": true (or fix the
title) and rerun. The script never accepts a near match on its own.

Usage:
  python3 verify_citations.py candidates.json --cutoff 2026-12-21 [--out paper-work]
         [--mailto you@example.org] [--min-sim 0.70] [--allow-no-abstract]
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

UA = "paperpilot-verify/0.2 (citation verification script)"


def http_get(url, headers=None, retries=3):
    hdrs = {"User-Agent": UA}
    hdrs.update(headers or {})
    delay = 2.0
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            if e.code == 404:
                return None
            raise
        except urllib.error.URLError:
            if attempt < retries - 1:
                time.sleep(delay)
                delay *= 2
                continue
            raise
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower()).split()


def sim(a, b):
    return difflib.SequenceMatcher(None, " ".join(norm(a)), " ".join(norm(b))).ratio()


def strip_tags(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()


def crossref(title, doi, mailto):
    q = {"mailto": mailto} if mailto else {}
    if doi:
        txt = http_get(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}?" + urllib.parse.urlencode(q))
        items = [json.loads(txt)["message"]] if txt else []
    else:
        q.update({"query.bibliographic": title, "rows": 5})
        txt = http_get("https://api.crossref.org/works?" + urllib.parse.urlencode(q))
        items = json.loads(txt)["message"]["items"] if txt else []
    out = []
    for it in items:
        dp = (it.get("issued") or it.get("published") or {}).get("date-parts", [[None]])[0]
        out.append({
            "source": "crossref",
            "title": (it.get("title") or [""])[0],
            "year": dp[0] if dp else None,
            "date": "-".join(str(x).zfill(2) for x in dp if x) if dp and dp[0] else None,
            "authors": [f"{a.get('family', '')}, {a.get('given', '')}".strip(", ") for a in it.get("author", [])],
            "venue": (it.get("container-title") or [""])[0],
            "doi": it.get("DOI"),
            "abstract": strip_tags(it.get("abstract")),
        })
    return out


def openalex_abstract(inv):
    if not inv:
        return ""
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def openalex(title, doi, mailto):
    q = {"mailto": mailto} if mailto else {}
    if doi:
        txt = http_get(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}?" + urllib.parse.urlencode(q))
        items = [json.loads(txt)] if txt else []
    else:
        q.update({"search": title, "per-page": 5})
        txt = http_get("https://api.openalex.org/works?" + urllib.parse.urlencode(q))
        items = json.loads(txt)["results"] if txt else []
    out = []
    for it in items:
        d = it.get("doi") or ""
        out.append({
            "source": "openalex",
            "title": it.get("title") or "",
            "year": it.get("publication_year"),
            "date": it.get("publication_date"),
            "authors": [a["author"]["display_name"] for a in it.get("authorships", [])],
            "venue": ((it.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
            "doi": d.replace("https://doi.org/", "") or None,
            "openalex": it.get("id"),
            "abstract": openalex_abstract(it.get("abstract_inverted_index")),
        })
    return out


def semantic_scholar(title, doi):
    key = os.environ.get("S2_API_KEY")
    hdr = {"x-api-key": key} if key else {}
    fields = "title,year,authors,venue,abstract,externalIds,publicationDate"
    try:
        if doi:
            txt = http_get(f"https://api.semanticscholar.org/graph/v1/paper/DOI:{doi}?fields={fields}", hdr, retries=2)
            items = [json.loads(txt)] if txt else []
        else:
            txt = http_get("https://api.semanticscholar.org/graph/v1/paper/search?"
                           + urllib.parse.urlencode({"query": title, "limit": 5, "fields": fields}), hdr, retries=2)
            items = json.loads(txt).get("data", []) if txt else []
    except Exception:
        return []  # rate-limited or offline: S2 is optional
    out = []
    for it in items:
        ext = it.get("externalIds") or {}
        out.append({
            "source": "semanticscholar",
            "title": it.get("title") or "",
            "year": it.get("year"),
            "date": it.get("publicationDate"),
            "authors": [a.get("name", "") for a in it.get("authors", [])],
            "venue": it.get("venue") or "",
            "doi": ext.get("DOI"),
            "s2": it.get("paperId"),
            "arxiv": ext.get("ArXiv"),
            "abstract": it.get("abstract") or "",
        })
    return out


def score(cand, rec):
    s = sim(cand.get("title", ""), rec["title"]) if cand.get("title") else 1.0
    if cand.get("year") and rec.get("year") and int(cand["year"]) == int(rec["year"]):
        s += 0.05
    return s


def bibkey(rec, used):
    fam = re.sub(r"[^A-Za-z]", "", (rec["authors"][0].split(",")[0].split()[-1] if rec["authors"] else "Anon"))
    word = next((w for w in norm(rec["title"]) if len(w) > 3 and w not in {"with", "from", "using", "towards", "toward"}), "work")
    key = f"{fam}{rec.get('year') or ''}{word.capitalize()}"
    base, n = key, 2
    while key in used:
        key = f"{base}{chr(ord('a') + n - 2)}"
        n += 1
    return key


def fetch_bibtex(doi, key):
    txt = http_get(f"https://doi.org/{urllib.parse.quote(doi)}", {"Accept": "application/x-bibtex"})
    if not txt:
        return None
    return re.sub(r"^@(\w+)\{[^,]*,", lambda m: f"@{m.group(1)}{{{key},", txt.strip(), count=1)


def manual_bibtex(rec, key):
    authors = " and ".join(rec["authors"]) or "Anonymous"
    return (f"@misc{{{key},\n  title = {{{rec['title']}}},\n  author = {{{authors}}},\n"
            f"  year = {{{rec.get('year') or ''}}},\n  note = {{{rec.get('venue') or ''}}}\n}}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates")
    ap.add_argument("--cutoff", required=True, help="YYYY-MM-DD; records on or after it are rejected")
    ap.add_argument("--out", default="paper-work")
    ap.add_argument("--mailto", default=os.environ.get("PAPERPILOT_MAILTO"))
    ap.add_argument("--min-sim", type=float, default=0.70)
    ap.add_argument("--sure", type=float, default=0.90)
    ap.add_argument("--allow-no-abstract", action="store_true",
                    help="accept entries with no abstract (mark them; use only for software, datasets, standards)")
    args = ap.parse_args()

    cands = json.load(open(args.candidates, encoding="utf-8"))
    os.makedirs(args.out, exist_ok=True)
    cmap_path = os.path.join(args.out, "citation_map.json")
    cmap = json.load(open(cmap_path, encoding="utf-8")) if os.path.exists(cmap_path) else {}
    seen = {(v.get("doi") or "").lower() for v in cmap.values() if v.get("doi")}
    rejected, review, bib = [], [], []

    for c in cands:
        title, doi = c.get("title", ""), c.get("doi")
        recs = []
        for fn in (lambda: crossref(title, doi, args.mailto), lambda: openalex(title, doi, args.mailto),
                   lambda: semantic_scholar(title, doi)):
            try:
                recs += fn()
            except Exception as e:  # one source down is not fatal
                print(f"  ! source error: {e}", file=sys.stderr)
            time.sleep(0.3)
        if not recs:
            rejected.append({**c, "reason": "no database record"})
            continue
        best = max(recs, key=lambda r: score(c, r))
        s = score(c, best)
        if s < args.min_sim:
            rejected.append({**c, "reason": f"best title match {s:.2f} < {args.min_sim}: {best['title']!r}"})
            continue
        if c.get("author") and not any(norm(c["author"])[-1:] == norm(a.split(",")[0])[-1:] or
                                       c["author"].lower() in a.lower() for a in best["authors"]):
            rejected.append({**c, "reason": f"first author {c['author']!r} not in {best['authors'][:3]}"})
            continue
        if s < args.sure and not c.get("confirmed"):
            review.append({**c, "found": {k: best.get(k) for k in ("title", "authors", "year", "venue", "doi")},
                           "match": round(s, 3)})
            continue
        # merge fields for the same work across sources
        same = [r for r in recs if sim(r["title"], best["title"]) > 0.9]
        merged = dict(best)
        for r in same:
            for k, v in r.items():
                if v and not merged.get(k):
                    merged[k] = v
            if len(r.get("abstract") or "") > len(merged.get("abstract") or ""):
                merged["abstract"] = r["abstract"]
        if not (merged.get("doi") or merged.get("s2") or merged.get("openalex")):
            rejected.append({**c, "reason": "no DOI or database id"})
            continue
        if not merged.get("abstract") and c.get("abstract") and c.get("abstract_url"):
            merged["abstract"], merged["abstract_url"] = c["abstract"], c["abstract_url"]
        if not merged.get("abstract") and not args.allow_no_abstract:
            rejected.append({**c, "reason": "no abstract in Crossref, OpenAlex or Semantic Scholar; "
                                             "read it on the publisher page and add abstract + abstract_url to the candidate"})
            continue
        date = merged.get("date") or (f"{merged['year']}-01-01" if merged.get("year") else None)
        if date and date[:10] >= args.cutoff:
            rejected.append({**c, "reason": f"dated {date}, not before cutoff {args.cutoff}"})
            continue
        if merged.get("doi") and merged["doi"].lower() in seen:
            continue
        key = bibkey(merged, cmap)
        entry = {k: merged.get(k) for k in ("title", "authors", "year", "venue", "doi", "s2", "openalex", "arxiv", "abstract", "abstract_url")}
        entry.update({"cluster": c.get("cluster"), "hint": c.get("hint"), "match": round(s, 3),
                      "verified_by": "+".join(sorted({r["source"] for r in same}))})
        cmap[key] = entry
        if merged.get("doi"):
            seen.add(merged["doi"].lower())
        print(f"OK  {key:28s} {s:.2f}  {merged['title'][:70]}")

    for key, e in cmap.items():
        b = fetch_bibtex(e["doi"], key) if e.get("doi") else None
        if b and e.get("year") and not re.search(r"\byear\s*=", b):
            b = b.rstrip().rstrip("}").rstrip().rstrip(",") + f", year={{{e['year']}}} }}"
        bib.append(b or manual_bibtex(e, key))

    json.dump(cmap, open(cmap_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    open(os.path.join(args.out, "refs.bib"), "w", encoding="utf-8").write("\n\n".join(bib) + "\n")
    json.dump(rejected, open(os.path.join(args.out, "rejected.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    json.dump(review, open(os.path.join(args.out, "review.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    for r in review:
        print(f"??  {r.get('title')}: near match {r['match']}, found {r['found']['title']!r} "
              f"({', '.join(r['found']['authors'][:2])}, {r['found']['year']}). Check, then set confirmed")
    for r in rejected:
        print(f"NO  {r.get('title') or r.get('doi')}: {r['reason']}")
    print(f"\n{len(cmap)} verified, {len(review)} to review, {len(rejected)} rejected. "
          f"Wrote {args.out}/citation_map.json, refs.bib, review.json, rejected.json")


if __name__ == "__main__":
    main()
