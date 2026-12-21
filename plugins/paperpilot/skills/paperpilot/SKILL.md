---
name: paperpilot
description: Turn raw research materials (idea notes, experiment logs, figures, a journal template) into a verified LaTeX manuscript through staged outline, literature, figures, writing and review-refinement passes.
---

# PaperPilot

A staged method for writing a full research manuscript from unstructured materials, adapted from PaperOrchestra (Song et al., "PaperOrchestra: A Multi-Agent Framework for Automated AI Research Paper Writing", COLM 2026, arXiv:2604.05018). The paper splits writing into specialised roles that each get a narrow job and a strict contract. Here one Claude session plays each role in turn, keeping every intermediate result as a file so each phase can be checked, rerun or handed to a human.

Use it for a new journal or conference paper, a thesis chapter, or a major rewrite. For small edits to an existing paper, use only the phase that fits (usually Phase 5).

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

Write the cutoff date and venue at the top of `worklog.json`.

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

1. **Plots:** write a script (matplotlib or pgfplots) that reads the actual data files named in the log. Never type numbers in by hand when a data file exists. Save vector output (PDF/EPS, as the venue wants) plus a PNG preview.
2. **Diagrams** (framework overview, pipeline, system architecture): TikZ, Graphviz or a drawing script.
3. **Critique loop (max 3 rounds):** open the PNG and check it against the objective: legibility at column width, axis labels and units, legend, colour-blind-safe palette, no overlaps or clipping, consistent fonts, and that the plotted values match the log. Fix and re-render.
4. **Caption:** plain text, concise, informative, no "Figure X:" prefix, no markdown.
Record every figure, its script and its data source in `worklog.json`.

## Phase 3: Literature pool and verification (`citation_map.json`, `refs.bib`)

1. **Discover:** run the search directions, cluster queries and every citation hint with the search tools available (web search, Consensus, Semantic Scholar, Crossref, publisher sites). Collect candidates with title, authors, year, venue.
2. **Verify each candidate** against a scholarly database, for example
   - `https://api.semanticscholar.org/graph/v1/paper/search?query=<title>&fields=title,year,authors,venue,abstract,externalIds,publicationDate&limit=5`
   - `https://api.crossref.org/works?query.bibliographic=<title>&rows=5`
   Accept only if: the title fuzzy-matches (similarity above 0.70, prefer exact year match), the record has a DOI/arXiv id/S2 id, an abstract can be read (from the database or the publisher page), and the date is before the cutoff. Drop anything that fails; never "fix" it from memory. Technical docs and software (ROS, Gazebo, datasets) that are not in the databases may be cited from their official page, marked `verified_by: official_url`.
3. **Deduplicate** by DOI / S2 id. Build `citation_map.json`: `{key: {title, authors, year, venue, doi, abstract, cluster, verified_by}}`, and generate `refs.bib` from it in the venue's style (keys like `Xie2024Energy`).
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

1. Compile (`latexmk -pdf`) and fix all errors, undefined references and citations first.
2. **Simulated review:** write a strict reviewer report for the target venue in JSON: strengths, weaknesses, questions, scores 1-4 for originality, quality, clarity, significance, soundness, presentation, and an overall 1-10 with an accept/reject decision. Be harsh about over-claiming, unsupported novelty, descriptive-only related work and citation padding. For more independence, the author may ask for this to be done by a separate subagent or another model.
3. **Revise as the author** ("rebuttal via revision"): turn each weakness and question into an edit in the paper itself (no separate response letter). If reviewers flag incremental novelty, sharpen the contrast in the Introduction and Related Work. Preserve listed strengths.
   - IGNORE requests for new experiments, baselines or data not in the log; do not promise future experiments to satisfy a reviewer. List such requests for the author instead.
   - Do not add limitations or caveats just to please the reviewer (the paper found this games the score). Keep the honest limitations paragraph from Phase 4.
   - Re-verify every number you touch against the log; only cite keys in `citation_map.json`.
4. Re-review the revised version with the same rubric. **Keep** the revision if the overall score rises, or ties with non-negative net sub-score change. **Revert** to the previous version and stop on any decrease, a negative tie, or after round 3. Log each round in `worklog.json` (`addressed_weaknesses`, `integrated_answers`, `actions_taken`, `ignored_requests`, scores before/after).

## Phase 6: Final checks before handing over

Run and report each check; fix failures:

- [ ] **Numbers:** every number in the text, tables and captions appears in the log or is derived from it (show the derivation for percentages). A script that extracts numbers from `paper.tex` and looks them up in the log helps.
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
