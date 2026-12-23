---
name: draftglider
description: Turn raw research materials (idea notes, experiment logs, figures, a journal template) into a verified LaTeX manuscript through staged outline, literature, figures, writing and review-refinement passes. Use when asked to write, draft or restructure a research paper, journal article, conference paper or thesis chapter from notes and results.
license: MIT
---

# DraftGlider

A staged method for writing a full research manuscript from unstructured materials, adapted from PaperOrchestra (Song et al., "PaperOrchestra: A Multi-Agent Framework for Automated AI Research Paper Writing", COLM 2026, arXiv:2604.05018). The paper splits writing into specialised roles that each get a narrow job and a strict contract. Here one Claude session plays each role in turn, keeping every intermediate result as a file so each phase can be checked, rerun or handed to a human.

Use it for a new journal or conference paper, a thesis chapter, or a major rewrite. For small edits to an existing paper, use only the phase that fits (usually Phase 5).

## Bundled scripts

Python 3, standard library only, in `scripts/` next to this file. Run them with the skill folder's absolute path, from the paper folder:

| Script | Phase | What it does |
| --- | --- | --- |
| `check_toolchain.py` | 0 | LaTeX, matplotlib, and access to Crossref, OpenAlex, Semantic Scholar and doi.org; writes `paper-work/toolchain.json` with a fallback for each gap |
| `log_tables_to_csv.py` | 2 | Turns every Markdown table in the experiment log into a CSV, so plots and tables read data, not prose |
| `verify_citations.py` | 3 | Checks candidates against Crossref, OpenAlex and Semantic Scholar; writes `citation_map.json`, `refs.bib`, `review.json`, `rejected.json` |
| `check_numbers.py` | 4-6 | Lists every number in `paper.tex` that does not appear in the author's materials |

## Ground rules (apply to every phase)

1. **The materials are the only source of truth for results.** Every number, table value, claim of improvement and experimental detail must trace to `experimental_log.md` (or the files it points to). Never invent, round differently, or "improve" a result. If something is missing, write `% TODO(author): ...` in the LaTeX and list it for the author.
2. **No citation from memory.** A paper may be cited only after it has been found by search AND verified against a scholarly database (Phase 3). Every `\cite{key}` must exist in `citation_map.json`. Never guess authors, years, venues or DOIs.
3. **Scope claims to the evidence.** Do not claim to beat or reach state of the art over a cited work unless that work is a baseline actually evaluated in the log. Other recent work is framed as concurrent, orthogonal or conceptual. Do not generalise beyond the datasets, maps, robots or conditions in the log.
4. **Date cutoff.** Agree a research cutoff date (default: today). Papers after it are not "prior work to beat".
5. **Files, not memory.** Keep a work folder (`paper-work/`) with the files named below, and update `worklog.json` after each phase.
6. **Human checkpoints.** Stop and show the author the outline (after Phase 1) and the verified reference pool (after Phase 3) before drafting. The author's corrections override the plan. Skip a checkpoint only if the author says to run straight through.

## Inputs (Phase 0: gather)

Collect or ask for, then save into `paper-work/inputs/`:

| File | What it holds |
| --- | --- |
| `idea.md` | Problem, method, contributions, equations, algorithm steps. Sparse notes are fine; denser notes give better method sections. |
| `experimental_log.md` | Setup, baselines, datasets/maps, metrics, raw result tables, ablations, observations. Link CSVs rather than paraphrasing them. |
| `template/` | The venue's LaTeX template (IEEE, Springer `sn-jnl`, Elsevier, or a local journal's). Its `\section` commands are the skeleton. |
| `guidelines.md` | The venue's author guidelines: page/word limit, abstract length and rules, required sections and statements, anonymity (single/double-blind), reference style, AI-use policy. Fetch them from the venue site and note the URL. |
| `figures/` | Optional existing figures. If empty, Phase 2 makes them. |
| `prior_own_work.md` | Optional: the authors' own earlier papers/preprints on this topic, so the new paper cites them and does not reuse their text. |

Then, before Phase 1:

1. **Toolchain.** Run `check_toolchain.py`. Tell the author what is missing and which fallback you will use: no LaTeX means you write `paper.tex` and say it was not compiled (the author compiles locally or on Overleaf); no matplotlib means pgfplots from the same CSVs; Semantic Scholar rate-limited (HTTP 429) is fine, Crossref and OpenAlex are enough. Offer to install what is missing, but do not install without asking.
2. **Template matches guidelines.** Compare the template with what `guidelines.md` asks for (document class, columns, reference style, anonymity). If they disagree, for example guidelines naming Springer `sn-jnl` while the template is plain `article`, stop and ask for the venue's official template, or point the author to its download page. Do not write a whole paper into the wrong template.
3. **Gaps in the materials.** List what the outline will need but the inputs lack (a baseline's settings, units, seeds, dataset sizes). Ask once, as one list, before writing.

Write the cutoff date, venue, toolchain result and any open questions at the top of `worklog.json`.

## Phase 1: Outline (`outline.json`)

Read ALL inputs together, then write one JSON object with three keys.

**`plotting_plan`**: array of figures that prove the main claims. Each: `figure_id` (meaningful, e.g. `fig_energy_vs_baseline`, never "Figure 3"), `title`, `plot_type` (`plot` or `diagram`; for a plot name the chart type in the objective), `data_source` (`idea.md`, `experimental_log.md` or `both`), `objective`, `aspect_ratio` (e.g. `16:9`, `4:3`, `1:1`; respect single vs double column).

**`intro_related_work_plan`**: search instructions, not prose. Keep the two scopes separate so they find different literature.

- `introduction_strategy` (macro, about 10-20 papers): `hook_hypothesis` (broad context), `problem_gap_hypothesis` (scoped strictly to what the log tests), `search_directions` (3-5 queries: real-world importance of the problem, surveys/reviews, 3-5 foundational papers of the sub-field).
- `related_work_strategy` (micro, about 20-50 papers depending on venue norms): 2-4 methodology clusters, each with `subsection_title`, `methodology_cluster`, `sota_investigation_mission` (recent work before the cutoff; do not hunt for new competitors that are not in the log), `limitation_hypothesis`, `limitation_search_queries` (narrow), `bridge_to_our_method`.

**`section_plan`**: every remaining section (Abstract, Method, Experiments/Results, Discussion, Conclusion, Appendix, plus venue-required statements) with subsections, `content_bullets` that point at exact sources ("formalise the turn-cost model using Eq. 2 in idea.md", not "describe the model"), and `citation_hints`.

- No orphan subsections: an X.1 needs an X.2, otherwise no subsections.
- `citation_hints` must be EXHAUSTIVE: every baseline, dataset/map, metric, algorithm, optimiser, simulator, robot platform, software framework and foundational method named in the inputs gets one, however well known. Format: `Author (Exact Title)` only if certain; otherwise `paper or technical report introducing '<exact name>'`. Never guess authors. (The paper's main remaining failure was missing ubiquitous citations, so be explicit.)
- Math only from idea.md/log; no invented variables.

**Checkpoint:** show the author the outline as a readable summary (figures, the gap statement, clusters, section bullets). Apply corrections.

## Phase 2: Figures (can run alongside Phase 3)

For each `plotting_plan` entry:

1. **Plots:** write a script (matplotlib or pgfplots) that reads the actual data files named in the log. Never type numbers in by hand when a data file exists. If the results exist only as Markdown tables in the log, run `log_tables_to_csv.py` first and plot from those CSVs. Keep each plotting script in `figures/` beside its output. Save vector output (PDF/EPS, as the venue wants) plus a PNG preview.
2. **Diagrams** (framework overview, pipeline, system architecture): TikZ, Graphviz or a drawing script.
3. **Critique loop (max 3 rounds):** open the PNG and check it against the objective: legibility at column width, axis labels and units, legend, colour-blind-safe palette, no overlaps or clipping, consistent fonts, and that the plotted values match the log. Fix and re-render.
4. **Caption:** plain text, concise, informative, no "Figure X:" prefix, no markdown.
Record every figure, its script and its data source in `worklog.json`.

## Phase 3: Literature pool and verification (`citation_map.json`, `refs.bib`)

1. **Discover:** run the search directions, cluster queries and every citation hint with the search tools available (web search, Consensus, Semantic Scholar, Crossref, OpenAlex, publisher sites). Write each candidate into `paper-work/candidates.json` with the title, DOI and first-author surname copied from a search result, never from memory: `{"title", "doi", "author", "year", "cluster", "hint"}`. If the author has a reference manager export (BibTeX, Zotero), add its entries as candidates too.
2. **Verify:** run `verify_citations.py paper-work/candidates.json --cutoff <YYYY-MM-DD> --out paper-work`. It accepts a candidate only if a database record matches the title (similarity of at least 0.70; the year only breaks ties) and the given surname as FIRST author, has a DOI or database id, has an abstract, and predates the cutoff. It merges Crossref, OpenAlex and Semantic Scholar, deduplicates by DOI, and builds `citation_map.json` and `refs.bib` (BibTeX from doi.org).
   - `review.json`: near matches (0.70 to 0.90) and records with no date. These are often a different paper with a similar title. Compare authors, year and venue yourself; add `"confirmed": true` only when it is the right paper, otherwise fix the title or drop it. Rerun.
   - `rejected.json`, "no abstract": many older papers have none in the open databases. Read the abstract on the publisher page and add `"abstract"` and `"abstract_url"` to the candidate, then rerun. Do not write an abstract from memory.
   - `rejected.json`, other reasons: drop the candidate, or find the correct record by search. Never "fix" an entry from memory.
   - "not checked": Crossref and OpenAlex could not be reached for that candidate. Its earlier verified entry, if any, is kept; if no candidate could be checked, the script writes nothing and exits 2. Fix the connection (`check_toolchain.py`) and rerun. Do not drop these candidates.
   - Software, datasets and standards that are not in the databases (ROS 2, Gazebo, a dataset page) may be cited from their official page: add them to `citation_map.json` by hand with `"manual": true`, `"verified_by": "official_url"` and `"official_url"`. Each run rebuilds the rest of the pool from `candidates.json`, so entries without `"manual": true` are dropped when their candidate is gone.
3. **Keys and style:** keep the generated keys (`Huang2002Optimal`) and switch the BibTeX style to the venue's. If the venue wants a different key scheme, rename in both `citation_map.json` and `refs.bib`.
4. **Checkpoint:** show the author the pool grouped by cluster with counts, and flag gaps (a citation hint with no verified paper).

## Phase 4: Writing

**4a. Introduction and Related Work** (from `intro_related_work_plan` + verified pool):

- Cite ONLY keys in `citation_map.json`. Use at least about 90% of the verified pool across these two sections; drop a paper from the pool rather than pad.
- Introduction: context, importance, the gap, contributions (as a list that matches what the log shows), paper organisation if the venue expects it.
- Related Work: comparative, grouped by cluster ("Several coverage planners [a, b, c] ..."), using each abstract to say something specific, and ending each cluster with its limitation and the bridge to this work. Synthesis, not a list of summaries.
- Position against the authors' own prior work explicitly when `prior_own_work.md` exists.

**4b. Remaining sections** (into the same `paper.tex`, leaving 4a's text and the preamble untouched):

- Method: formal definitions, equations and algorithms grounded in idea.md.
- Experiments/Results: tables built from the log with `booktabs` (`\toprule`, `\midrule`, `\bottomrule`), exact values, units, best values marked consistently; ablations and qualitative analysis (what works, what does not, why). Include every planned figure, referenced in the text, described faithfully to what it actually shows; place figures and tables before the Conclusion unless in an appendix.
- An honest limitations paragraph drawn from the log, and a conclusion that claims nothing new.
- Abstract last, to the venue's length rules (e.g. 150-250 words; some journals forbid abbreviations or citations in it).
- Title: specific and matched to the evidence.
- Venue statements: data/code availability, funding, competing interests, author contributions, ethics, and the AI-use disclosure (see Phase 6).

**LaTeX hygiene:** keep the template's preamble; matching `\begin`/`\end` (e.g. `figure*` closed with `figure*`); exact figure filenames with extensions; no misspelt packages (`cleveref`, not `cleverref`).

## Phase 5: Review-and-refine loop (max 3 rounds)

1. Compile (`latexmk -pdf -interaction=nonstopmode`) and fix all errors, undefined references and citations first, and every BibTeX warning (an empty year or missing field shows as a bad reference). Without LaTeX, check `\begin`/`\end` pairs, `\ref`/`\label` pairs and `\cite` keys against `refs.bib` by script instead, and say that the PDF was not built.
2. **Simulated review:** write a strict reviewer report for the target venue in JSON: strengths, weaknesses, questions, scores 1-4 for originality, quality, clarity, significance, soundness, presentation, and an overall 1-10 with an accept/reject decision. Be harsh about over-claiming, unsupported novelty, descriptive-only related work and citation padding. For more independence, the author may ask for this to be done by a separate subagent or another model.
3. **Revise as the author** ("rebuttal via revision"): turn each weakness and question into an edit in the paper itself (no separate response letter). If reviewers flag incremental novelty, sharpen the contrast in the Introduction and Related Work. Preserve listed strengths.
   - IGNORE requests for new experiments, baselines or data not in the log; do not promise future experiments to satisfy a reviewer. List such requests for the author instead.
   - Do not add limitations or caveats just to please the reviewer (the paper found this games the score). Keep the honest limitations paragraph from Phase 4.
   - Re-verify every number you touch against the log; only cite keys in `citation_map.json`.
4. Re-review the revised version with the same rubric. **Keep** the revision if the overall score rises, or ties with non-negative net sub-score change. **Revert** to the previous version and stop on any decrease, a negative tie, or after round 3. Log each round in `worklog.json` (`addressed_weaknesses`, `integrated_answers`, `actions_taken`, `ignored_requests`, scores before/after).

## Phase 6: Final checks before handing over

Run and report each check; fix failures:

- [ ] **Numbers:** run `check_numbers.py paper.tex paper-work/inputs/ paper-work/data/`. Every number it lists must be traced to the sources (write the derivation of each computed percentage in `worklog.json`) or fixed. Small integers (0-10) and years are skipped; check those by reading.
- [ ] **Citations:** every `\cite` key is in `refs.bib`; every `refs.bib` entry is cited and verified (DOI/id present); re-resolve every DOI (`https://doi.org/<doi>` or Crossref) and confirm the title matches. No entry from memory.
- [ ] **Claims:** no "state of the art" or "outperforms" over anything not evaluated in the log; contributions list matches the results.
- [ ] **Venue compliance:** page/word limits, abstract rules, section order, reference style, required statements, figure formats.
- [ ] **Anonymity** (if double-blind): no names, affiliations, acknowledgements, self-identifying links or "our previous work [x]" phrasing; put identifying items in a separate title page as the venue requires.
- [ ] **Originality:** no text reused from the authors' earlier papers or preprints beyond short, cited quotes; the new paper adds new content.
- [ ] **AI-use disclosure:** draft a statement in the venue's required place saying which tools were used and for what (e.g. drafting, literature search, figure scripts, language editing), and that the authors checked all content, results and references and take full responsibility. Never list an AI as an author. Follow the publisher's policy (Springer, IEEE, Elsevier all require disclosure of generative AI use in writing).
- [ ] **Compiles clean** with no warnings about undefined references, and the PDF looks right.

Optional last pass: run the author's own writing-style or humanizer skill on the prose, then repeat the Numbers and Citations checks, because style edits can change facts.

## Deliverables

`paper.tex`, `refs.bib`, `figures/` (with scripts), compiled `paper.pdf`, `outline.json`, `citation_map.json`, `worklog.json`, and a short note for the author listing: TODOs, unverifiable or dropped citations, ignored reviewer requests (possible future experiments), and anything they must confirm (author list, title, statements).

## What this method does not do

It does not run experiments, judge whether the science is sound, or replace the supervisor's and co-authors' reading. The paper's authors note a remaining quality gap to human-written papers and recommend human-in-the-loop use; treat the output as a strong draft that the authors own and verify.
