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
default 0.70; a matching year only breaks ties between records), the record's FIRST author has
the given surname if one is given, it has a DOI or other id, it has an abstract (from a database,
or from the candidate's own "abstract" with an "abstract_url"), and it is dated before --cutoff
(YYYY-MM-DD).
A match below --sure (default 0.90), or a record with no date, goes to review.json instead, with
the record found. Check it, then add "confirmed": true (or fix the title) and rerun. The script
never accepts a near match or an undated record on its own.

Each run rebuilds the pool from the current candidates, so a candidate you remove disappears from
citation_map.json and refs.bib. Entries you added to citation_map.json by hand with
"manual": true (software, standards) are kept. A DOI whose BibTeX cannot be fetched gets a
fallback entry and a warning; it does not stop the run.

If Crossref and OpenAlex both cannot be reached for a candidate (offline, firewall, outage), the
candidate is reported as not checked, and an entry verified for it on an earlier run is kept.
If they cannot be reached for any candidate, nothing is written and the exit code is 2.

Usage:
  python3 verify_citations.py candidates.json --cutoff 2026-12-21 [--out paper-work]
         [--mailto you@example.org] [--min-sim 0.70] [--allow-no-abstract]
"""
import argparse
import datetime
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

UA = "draftglider-verify/0.2 (citation verification script)"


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


class OptionalSourceError(Exception):
    """A source that may be down without stopping verification (Semantic Scholar)."""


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
    except Exception as e:  # rate-limited or offline: S2 is optional, but say so
        raise OptionalSourceError(f"Semantic Scholar skipped: {e}") from e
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


def title_sim(cand, rec):
    if cand.get("title"):
        return sim(cand["title"], rec["title"])
    # looked up by DOI only: accept the record that carries that DOI
    return 1.0 if (rec.get("doi") or "").lower() == (cand.get("doi") or "").lower() else 0.0


def rank(cand, rec):
    """Order records: title similarity first, a matching year only breaks ties."""
    year_ok = bool(cand.get("year") and rec.get("year") and int(cand["year"]) == int(rec["year"]))
    return (round(title_sim(cand, rec), 3), year_ok)


def surname(name):
    """Last-name token of 'Family, Given' or 'Given Family'."""
    name = name or ""
    part = name.split(",")[0] if "," in name else name
    toks = norm(part)
    return toks[-1] if toks else ""


def first_author_ok(cand_author, rec):
    if not rec.get("authors"):
        return False
    return norm(cand_author)[-1:] == [surname(rec["authors"][0])]


def same_work(a, b):
    """True only if two records are the same paper: same title, no conflicting DOI, same first author."""
    if sim(a["title"], b["title"]) <= 0.9:
        return False
    da, db = (a.get("doi") or "").lower(), (b.get("doi") or "").lower()
    if da and db and da != db:
        return False
    if a.get("authors") and b.get("authors") and surname(a["authors"][0]) != surname(b["authors"][0]):
        return False
    return True


def bibkey(rec, used):
    fam = re.sub(r"[^A-Za-z]", "", (rec["authors"][0].split(",")[0].split()[-1] if rec["authors"] else "Anon"))
    word = next((w for w in norm(rec["title"]) if len(w) > 3 and w not in {"with", "from", "using", "towards", "toward"}), "work")
    key = f"{fam}{rec.get('year') or ''}{word.capitalize()}"
    base, n = key, 2
    while key in used:
        key = f"{base}{chr(ord('a') + n - 2)}"
        n += 1
    return key


# TeX commands allowed in BibTeX fetched from doi.org: accents, symbols, font styles and Greek letters.
# Anything else (\input, \write, \openin, \def, \csname, ...) could run when the paper is compiled (CWE-74).
SAFE_TEX = {
    "textit", "textbf", "textsc", "textrm", "textsf", "texttt", "emph", "textsuperscript", "textsubscript",
    "mathrm", "mathit", "mathbf", "mathsf", "mathcal", "mathbb", "ensuremath", "textendash", "textemdash",
    "textquoteleft", "textquoteright", "textquotedblleft", "textquotedblright", "textbackslash", "textunderscore",
    "textasciitilde", "textasciicircum", "textregistered", "texttrademark", "textcopyright", "textdegree", "times",
    "pm", "mp", "le", "ge", "leq", "geq", "neq", "approx", "sim", "cdot", "ldots", "dots", "infty", "rightarrow",
    "leftarrow", "to", "sqrt", "frac", "prime", "circ", "o", "O", "ae", "AE", "aa", "AA", "l", "L", "ss", "i", "j",
    "oe", "OE", "c", "v", "u", "H", "k", "r", "d", "b", "t", "alpha", "beta", "gamma", "delta", "epsilon",
    "varepsilon", "zeta", "eta", "theta", "vartheta", "iota", "kappa", "lambda", "mu", "nu", "xi", "pi", "rho",
    "sigma", "tau", "upsilon", "phi", "varphi", "chi", "psi", "omega", "Gamma", "Delta", "Theta", "Lambda", "Xi",
    "Pi", "Sigma", "Upsilon", "Phi", "Psi", "Omega",
}


def entry_end(txt):
    """Index just past the brace that closes the entry opened at the start of txt, or None if unbalanced.
    BibTeX counts every brace, escaped or not, so this does too."""
    depth = 0
    for i, ch in enumerate(txt):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
            if depth < 0:
                return None
    return None


def safe_bibtex(txt):
    """True if txt is one ordinary BibTeX entry and uses only harmless TeX commands."""
    m = re.match(r"@(\w+)\s*\{", txt)
    if not m or m.group(1).lower() in {"preamble", "string", "comment"}:
        return False
    end = entry_end(txt)
    if end is None or txt[end:].strip():
        return False  # unbalanced braces, or a second entry such as @preamble after the first
    for name in re.findall(r"\\([A-Za-z]+)", txt):
        if name not in SAFE_TEX:
            return False
    return "^^" not in txt  # TeX's ^^ escapes can spell any command


def fetch_bibtex(doi, key):
    txt = http_get(f"https://doi.org/{urllib.parse.quote(doi)}", {"Accept": "application/x-bibtex"})
    if not txt:
        return None
    txt = re.sub(r"^@(\w+)\{[^,]*,", lambda m: f"@{m.group(1)}{{{key},", txt.strip(), count=1)
    if not safe_bibtex(txt):
        print(f"  {doi}: BibTeX from doi.org has extra entries or unexpected TeX commands; writing an escaped entry")
        return None
    return txt


def record_url(rec):
    if rec.get("doi"):
        return f"https://doi.org/{rec['doi']}"
    if rec.get("arxiv"):
        return f"https://arxiv.org/abs/{rec['arxiv']}"
    if rec.get("official_url") or rec.get("url"):
        return rec.get("official_url") or rec.get("url")
    if rec.get("s2"):
        return f"https://www.semanticscholar.org/paper/{rec['s2']}"
    return rec.get("openalex")


TEX_ESCAPES = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
               "%": r"\%", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}"}


def tex_escape(s):
    """Make database text literal in TeX, so a title or author name cannot carry commands (CWE-74)."""
    return "".join(TEX_ESCAPES.get(ch, ch) for ch in str(s))


def url_safe(s):
    """DOIs, URLs and arXiv ids never need braces, backslashes or whitespace; drop them so a field cannot break out."""
    return re.sub(r"[{}\\\s]", "", str(s))


def manual_bibtex(rec, key):
    authors = " and ".join(tex_escape(a) for a in rec.get("authors") or []) or "Anonymous"
    fields = [("title", tex_escape(rec.get("title") or "")), ("author", authors),
              ("year", url_safe(rec.get("year") or "")), ("note", tex_escape(rec.get("venue") or ""))]
    if rec.get("doi"):
        fields.append(("doi", url_safe(rec["doi"])))
    if rec.get("arxiv"):
        fields += [("eprint", url_safe(rec["arxiv"])), ("archivePrefix", "arXiv")]
    url = record_url(rec)
    if url:
        fields.append(("url", url_safe(url)))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields if v != "")
    return f"@misc{{{key},\n{body}\n}}"


def iso_date(s):
    try:
        return datetime.date.fromisoformat(s).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{s!r} is not a date in YYYY-MM-DD form") from None


def find_previous(c, old):
    """The entry verified for this candidate on an earlier run, if any (same DOI, or same title and first author)."""
    doi = (c.get("doi") or "").lower()
    if doi:
        for key, e in old.items():
            if (e.get("doi") or "").lower() == doi:
                return key, e
    for key, e in old.items():
        if doi and e.get("doi"):
            continue  # both have a DOI and they differ: a different paper, however close the title
        if c.get("title") and e.get("title") and sim(c["title"], e["title"]) >= 0.9:
            if not c.get("author") or first_author_ok(c["author"], e):
                return key, e
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("candidates")
    ap.add_argument("--cutoff", required=True, type=iso_date, help="YYYY-MM-DD; records on or after it are rejected")
    ap.add_argument("--out", default="paper-work")
    ap.add_argument("--mailto", default=os.environ.get("DRAFTGLIDER_MAILTO") or os.environ.get("PAPERPILOT_MAILTO"))
    ap.add_argument("--min-sim", type=float, default=0.70)
    ap.add_argument("--sure", type=float, default=0.90)
    ap.add_argument("--allow-no-abstract", action="store_true",
                    help="accept entries with no abstract (mark them; use only for software, datasets, standards)")
    args = ap.parse_args()

    cands = json.load(open(args.candidates, encoding="utf-8"))
    if not isinstance(cands, list) or not all(isinstance(c, dict) for c in cands):
        print(f"{args.candidates} must be a JSON list of candidate objects, like [{{\"title\": \"...\"}}].",
              file=sys.stderr)
        return 2
    os.makedirs(args.out, exist_ok=True)
    cmap_path = os.path.join(args.out, "citation_map.json")
    old = json.load(open(cmap_path, encoding="utf-8")) if os.path.exists(cmap_path) else {}
    # rebuild from the current candidates; keep only entries the author added by hand
    cmap = {k: v for k, v in old.items() if v.get("manual")}
    seen = {(v.get("doi") or "").lower() for v in cmap.values() if v.get("doi")}
    rejected, review, bib, unchecked = [], [], [], []
    verified = []  # keys are given after the loop, so a kept entry keeps its old key
    kept_dois = set()

    for c in cands:
        title, doi = c.get("title", ""), c.get("doi")
        recs, down = [], 0
        for fn in (lambda: crossref(title, doi, args.mailto), lambda: openalex(title, doi, args.mailto),
                   lambda: semantic_scholar(title, doi)):
            try:
                recs += fn()
            except OptionalSourceError as e:
                print(f"  ! {e}", file=sys.stderr)
            except Exception as e:  # one source down is not fatal
                down += 1
                print(f"  ! source error: {e}", file=sys.stderr)
            time.sleep(0.3)
        if not recs and down == 2:
            # Crossref and OpenAlex both failed: this says nothing about the paper, so keep what was verified before
            prev = find_previous(c, old)
            if prev and prev[0] not in cmap:
                cmap[prev[0]] = prev[1]
                if prev[1].get("doi"):
                    seen.add(prev[1]["doi"].lower())
                    kept_dois.add(prev[1]["doi"].lower())
            unchecked.append({**c, "kept": prev[0] if prev else None})
            continue
        if not recs:
            rejected.append({**c, "reason": "no database record"})
            continue
        if c.get("author"):
            # the first author must match; a coauthor with that surname is a different paper
            recs = [r for r in recs if first_author_ok(c["author"], r)] or recs
        best = max(recs, key=lambda r: rank(c, r))
        s = title_sim(c, best)  # raw similarity: the year never lifts a match over a threshold
        if s < args.min_sim:
            rejected.append({**c, "reason": f"best title match {s:.2f} < {args.min_sim}: {best['title']!r}"})
            continue
        if c.get("author") and not first_author_ok(c["author"], best):
            rejected.append({**c, "reason": f"first author is not {c['author']!r}: {best['authors'][:3]}"})
            continue
        if s < args.sure and not c.get("confirmed"):
            review.append({**c, "found": {k: best.get(k) for k in ("title", "authors", "year", "venue", "doi")},
                           "match": round(s, 3), "why": "near title match"})
            continue
        # merge fields only from records that are the same work (same title, DOI and first author)
        same = [r for r in recs if r is best or same_work(best, r)]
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
        if not date and not c.get("confirmed"):
            review.append({**c, "found": {k: merged.get(k) for k in ("title", "authors", "year", "venue", "doi")},
                           "match": round(s, 3), "why": "no date in any database; check it is before the cutoff"})
            continue
        if date and date[:10] >= args.cutoff:  # both are YYYY-MM-DD, so string order is date order
            rejected.append({**c, "reason": f"dated {date}, not before cutoff {args.cutoff}"})
            continue
        if merged.get("doi") and merged["doi"].lower() in seen:
            continue
        entry = {k: merged.get(k) for k in ("title", "authors", "year", "venue", "doi", "s2", "openalex", "arxiv", "abstract", "abstract_url")}
        entry.update({"cluster": c.get("cluster"), "hint": c.get("hint"), "match": round(s, 3),
                      "verified_by": "+".join(sorted({r["source"] for r in same}))})
        verified.append((merged, entry, s))
        if merged.get("doi"):
            seen.add(merged["doi"].lower())

    for merged, entry, s in verified:
        if merged.get("doi") and merged["doi"].lower() in kept_dois:
            continue  # the same paper was kept from the earlier run under its old key
        key = bibkey(merged, cmap)
        cmap[key] = entry
        print(f"OK  {key:28s} {s:.2f}  {merged['title'][:70]}")

    if cands and len(unchecked) == len(cands):
        print("Crossref and OpenAlex could not be reached for any candidate, so nothing was verified. "
              f"The files in {args.out}/ were left as they were. Check the connection (python3 check_toolchain.py) "
              "and rerun.", file=sys.stderr)
        return 2

    failed_bib = []
    for key, e in cmap.items():
        b = None
        if e.get("doi"):
            try:
                b = fetch_bibtex(e["doi"], key)
            except Exception as ex:  # one publisher down must not lose the other entries
                failed_bib.append(key)
                print(f"  ! BibTeX for {key} ({e['doi']}) failed: {ex}; wrote a fallback entry", file=sys.stderr)
        if b and e.get("year") and not re.search(r"\byear\s*=", b):
            # drop only the entry's own closing brace, then add the year as the last field
            b = re.sub(r"\s*\}\s*$", "", b, count=1).rstrip().rstrip(",") + f", year={{{e['year']}}} }}"
        bib.append(b or manual_bibtex(e, key))

    json.dump(cmap, open(cmap_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    open(os.path.join(args.out, "refs.bib"), "w", encoding="utf-8").write("\n\n".join(bib) + "\n")
    json.dump(rejected, open(os.path.join(args.out, "rejected.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    json.dump(review, open(os.path.join(args.out, "review.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    for r in review:
        print(f"??  {r.get('title')}: {r['why']} ({r['match']}), found {r['found']['title']!r} "
              f"({', '.join((r['found']['authors'] or [])[:2])}, {r['found']['year']}). Check, then set confirmed")
    for k in failed_bib:
        print(f"!!  {k}: BibTeX not fetched from doi.org; fallback @misc written. Rerun later or fix by hand")
    for r in rejected:
        print(f"NO  {r.get('title') or r.get('doi')}: {r['reason']}")
    for r in unchecked:
        kept = f"kept {r['kept']} from the earlier run" if r["kept"] else "not in the pool"
        print(f"--  {r.get('title') or r.get('doi')}: not checked, Crossref and OpenAlex unreachable; {kept}. Rerun later")
    print(f"\n{len(cmap)} verified, {len(review)} to review, {len(rejected)} rejected, {len(unchecked)} not checked. "
          f"Wrote {args.out}/citation_map.json, refs.bib, review.json, rejected.json")


if __name__ == "__main__":
    sys.exit(main())
