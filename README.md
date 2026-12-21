# PaperPilot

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

### Changes from the paper

- It keeps an honest limitations paragraph. In the paper, the refinement agent was told never to state a limitation.
- It adds human checkpoints and final checks before handing over: numbers against the log, DOI re-resolution, double-blind anonymity, text reuse from your earlier papers, and the AI-use disclosure that Springer, IEEE and Elsevier require.
- It works with any journal or conference template, not only CVPR and ICLR.

## Install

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

The repository is private, so git on your machine needs access to it. On a machine without a GitHub SSH key, run `gh auth login` and `gh auth setup-git`, and set `CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1`.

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
.claude/settings.json                    Claude Code settings for working on this repo
.github/                                 CI, PR title check, Release Please
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for how changes and releases work.

## Licence

MIT. See [LICENSE](LICENSE).
