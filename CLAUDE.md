# DraftGlider

A Claude Code plugin marketplace with one plugin, `draftglider`, which holds one skill. The skill writes research papers from raw materials. It is adapted from PaperOrchestra (arXiv:2604.05018).

## Layout

- `.claude-plugin/marketplace.json`: the marketplace catalog. Its entry `name` must equal the `name` in the plugin's `plugin.json`.
- `plugins/draftglider/.claude-plugin/plugin.json`: plugin manifest. `version` lives here only.
- `plugins/draftglider/skills/draftglider/SKILL.md`: the skill. This is the product.
- `.github/release-please/`: Release Please config, manifest and `version.txt`.

## Rules

- Conventional Commits for every commit and PR title. PRs are squash merged, so the title is the commit on `main`.
- Never edit `version`, the manifest, `version.txt` or `CHANGELOG.md` by hand. Release Please does it.
- No Claude attribution in commits or PRs: no `Co-Authored-By` trailer, session link or "Generated with" line. `.claude/settings.json` turns these off.
- Run `claude plugin validate .` and `claude plugin validate ./plugins/draftglider` before pushing.
- Keep the skill's ground rules intact: results only from the author's materials, no citation from memory, claims scoped to the evidence, AI-use disclosure.
- Write the skill for an agent reader: direct instructions, exact file names, no filler. Keep `SKILL.md` under about 500 lines. Put long reference material in `skills/draftglider/references/` and link it from `SKILL.md`.
- Plain English in docs, without em dashes.
