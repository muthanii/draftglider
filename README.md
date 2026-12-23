# DraftGlider

![DraftGlider: from research notes and experiment logs to a LaTeX paper with verified citations](assets/social-preview.png)

<div align="center">

[![skills.sh](https://img.shields.io/badge/skills.sh-npx%20skills%20add%20muthanii%2Fdraftglider-000000?logo=vercel&logoColor=white)](https://skills.sh)
[![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757?logo=anthropic&logoColor=white)](https://code.claude.com/docs/en/plugins)
[![Release](https://img.shields.io/github/v/tag/muthanii/draftglider?label=release&sort=semver)](https://github.com/muthanii/draftglider/tags)
[![CI](https://github.com/muthanii/draftglider/actions/workflows/ci.yml/badge.svg)](https://github.com/muthanii/draftglider/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/muthanii/draftglider)](LICENSE)
[![Based on PaperOrchestra](https://img.shields.io/badge/based%20on-PaperOrchestra%20(arXiv%3A2604.05018)-B31B1B?logo=arxiv&logoColor=white)](https://arxiv.org/abs/2604.05018)

<a href="https://www.producthunt.com/products/paperpilot-6/reviews/new?utm_source=badge-product_review&amp;utm_medium=badge&amp;utm_source=badge-paperpilot-6" target="_blank"><img src="https://api.producthunt.com/widgets/embed-image/v1/product_review.svg?product_id=1433498&amp;theme=light" alt="DraftGlider - Research notes in, LaTeX paper with verified citations out | Product Hunt" width="250" height="54" /></a>

</div>

DraftGlider is a Claude Code plugin with one skill, `draftglider`. It turns raw research materials into a LaTeX manuscript you can submit: idea notes, an experiment log, figures, and the target journal's template and author guidelines.

DraftGlider was called PaperPilot until December 2026. It was renamed to avoid confusion with an unrelated research system of that name. Old links to `muthanii/paperpilot` redirect here.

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
npx skills add muthanii/draftglider
```

This installs the `draftglider` skill for Claude Code, Codex, Cursor and the other agents that [skills](https://github.com/vercel-labs/skills) supports.

### Claude Code plugin

In Claude Code:

```text
/plugin marketplace add muthanii/draftglider
/plugin install draftglider@draftglider
```

Or from a shell:

```bash
claude plugin marketplace add muthanii/draftglider
claude plugin install draftglider@draftglider
```

The repository is public. On a machine without a GitHub SSH key, set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1` so Claude Code clones over HTTPS.

## Use

Run `/draftglider:draftglider`, or ask Claude to write a paper from your materials. For example: "Write a paper for Intelligent Service Robotics from `idea.md` and `results/`."

## Update

New versions come from release tags. To update:

```text
/plugin marketplace update draftglider
```

You can also turn on auto-update for the `draftglider` marketplace under **Marketplaces** in `/plugin`.

If you installed it as PaperPilot, remove the old plugin and marketplace, then install DraftGlider as shown above:

```text
/plugin uninstall paperpilot@paperpilot
/plugin marketplace remove paperpilot
```

With the skills CLI, run `npx skills add muthanii/draftglider` again.

## Repository layout

```text
.claude-plugin/marketplace.json          marketplace catalog
plugins/draftglider/.claude-plugin/plugin.json   plugin manifest (version)
plugins/draftglider/skills/draftglider/SKILL.md   the skill
plugins/draftglider/skills/draftglider/scripts/   helper scripts the skill runs
tests/                                   tests for the bundled scripts (python3 -m unittest discover -s tests)
assets/                                  README image, social preview, mascot and their HTML sources
.claude/settings.json                    Claude Code settings for working on this repo
.github/                                 CI, PR title check, Release Please
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how changes and releases work.

## Licence

MIT. See [LICENSE](LICENSE).
