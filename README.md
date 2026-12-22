# PaperPilot

![PaperPilot: from research notes and experiment logs to a LaTeX paper with verified citations](assets/social-preview.png)

<div align="center">

[![skills.sh](https://img.shields.io/badge/skills.sh-npx%20skills%20add%20muthanii%2Fpaperpilot-000000?logo=vercel&logoColor=white)](https://skills.sh)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=anthropic&logoColor=white)](https://code.claude.com/docs/en/plugins)
[![Release](https://img.shields.io/github/v/tag/muthanii/paperpilot?label=release&sort=semver)](https://github.com/muthanii/paperpilot/tags)
[![CI](https://github.com/muthanii/paperpilot/actions/workflows/ci.yml/badge.svg)](https://github.com/muthanii/paperpilot/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/muthanii/paperpilot)](LICENSE)
[![Based on PaperOrchestra](https://img.shields.io/badge/based%20on-PaperOrchestra%20(arXiv%3A2604.05018)-B31B1B?logo=arxiv&logoColor=white)](https://arxiv.org/abs/2604.05018)

<a href="https://www.producthunt.com/products/paperpilot-6/reviews/new?utm_source=badge-product_review&amp;utm_medium=badge&amp;utm_source=badge-paperpilot-6" target="_blank"><img src="https://api.producthunt.com/widgets/embed-image/v1/product_review.svg?product_id=1433498&amp;theme=light" alt="PaperPilot - Research notes in, LaTeX paper with verified citations out | Product Hunt" width="250" height="54" /></a>

</div>

PaperPilot is a Claude Code plugin with one skill, `paperpilot`. It turns raw research materials into a LaTeX manuscript you can submit: idea notes, an experiment log, figures, and the target journal's template and author guidelines.

The method is adapted from PaperOrchestra (Song, Song, Pfister and Yoon, *PaperOrchestra: A Multi-Agent Framework for Automated AI Research Paper Writing*, COLM 2026, [arXiv:2604.05018](https://arxiv.org/abs/2604.05018)). One Claude session plays each of the paper's agents in turn, and every intermediate result is kept as a file.

## What it does

| Phase | Output |
| --- | --- |
| 0. Gather inputs | `idea.md`, `experimental_log.md`, template, `guidelines.md`, figures |
| 1. Outline | `outline.json`: figure plan, literature search plan, section plan with citation hints |
| 2. Figures | Plots from your real data files, diagrams, plain-text captions |
| 3. Literature | Candidates checked against Semantic Scholar or Crossref; `citation_map.json` and `refs.bib` |
| 4. Writing | Introduction and Related Work from verified papers only, then the other sections, with exact numbers from your log |
| 5. Review and refine | Up to 3 rounds of simulated peer review; a revision is kept only if the score goes up |
| 6. Final checks | Numbers, citations, claims, venue rules, anonymity, originality, AI-use statement, clean compile |

It stops twice for your approval: after the outline, and after the reference list.

### Bundled scripts

The skill ships four Python scripts that use only the standard library, so they run anywhere Python 3 does:

| Script | Use |
| --- | --- |
| `check_toolchain.py` | Checks LaTeX, matplotlib and access to the scholarly APIs, and names a fallback for each gap |
| `log_tables_to_csv.py` | Turns Markdown tables in your experiment log into CSV files for plots and tables |
| `verify_citations.py` | Checks references against Crossref, OpenAlex and Semantic Scholar, sends near matches for review, and writes `refs.bib` from doi.org |
| `check_numbers.py` | Lists every number in the paper that is not in your materials |

### Changes from the paper

- It keeps an honest limitations paragraph. In the paper, the refinement agent was told never to state a limitation.
- It adds human checkpoints and final checks before handing over: numbers against the log, DOI re-resolution, double-blind anonymity, text reuse from your earlier papers, and the AI-use disclosure that Springer, IEEE and Elsevier require.
- It works with any journal or conference template, not only CVPR and ICLR, and stops if the template does not match the venue's guidelines.
- It checks the machine first and falls back when LaTeX, matplotlib or an API is missing.

## Install

### Any agent (skills.sh)

```bash
npx skills add muthanii/paperpilot
```

This installs the `paperpilot` skill for Claude Code, Codex, Cursor and the other agents that [skills](https://github.com/vercel-labs/skills) supports.

### Claude Code plugin

In Claude Code:

```text
/plugin marketplace add muthanii/paperpilot
/plugin install paperpilot@paperpilot
```

Or from a shell:

```bash
claude plugin marketplace add muthanii/paperpilot
claude plugin install paperpilot@paperpilot
```

The repository is public. On a machine without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` so Claude Code clones over HTTPS.

## Use

Run `/paperpilot:paperpilot`, or ask Claude to write a paper from your materials. For example: "Write a paper for Intelligent Service Robotics from `idea.md` and `results/`."

## Update

New versions come from release tags. To update:

```text
/plugin marketplace update paperpilot
```

You can also turn on auto-update for the `paperpilot` marketplace under **Marketplaces** in `/plugin`.

## Repository layout

```text
.claude-plugin/marketplace.json          marketplace catalog
plugins/paperpilot/.claude-plugin/plugin.json   plugin manifest (version)
plugins/paperpilot/skills/paperpilot/SKILL.md   the skill
plugins/paperpilot/skills/paperpilot/scripts/   helper scripts the skill runs
tests/                                   tests for the bundled scripts (python3 -m unittest discover -s tests)
assets/                                  README image, social preview, mascot and their HTML sources
.claude/settings.json                    Claude Code settings for working on this repo
.github/                                 CI, PR title check, Release Please
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how changes and releases work.

## Licence

MIT. See [LICENSE](LICENSE).
