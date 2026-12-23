# Commits and releases

## Make a change

1. Make a branch from `main`.
2. Commit the change and push the branch.
3. Open a pull request against `main`.
4. When all checks pass, squash merge the pull request.

The pull request title becomes the commit message on `main`.

## Commit messages

Release Please reads the commit messages to set the next version and write the changelog. Each commit message and pull request title must use this format:

```text
<type>(<optional scope>): <description>
```

| Type | Use for | Version change |
| --- | --- | --- |
| `feat` | A new phase, check or behaviour in the skill | Minor |
| `fix` | A wrong or unclear instruction | Patch |
| `docs` | README and other documentation only | None |
| `ci` | CI and release workflows | None |
| `chore` | Maintenance | None |
| `refactor` | A rewrite that does not change behaviour | None |

For a breaking change, add `!` after the type, for example `feat!: rename the outline keys`.

## Versions

Do not edit versions or `CHANGELOG.md` by hand. Release Please keeps these in step:

- `plugins/draftglider/.claude-plugin/plugin.json` (`version`), which Claude Code uses to decide when users get an update
- `.github/release-please/manifest.json`
- `.github/release-please/version.txt`
- `CHANGELOG.md`

Do not add `version` to the marketplace entry: Claude Code reads it from `plugin.json`.

## Checks

CI runs on each pull request:

- `claude plugin validate` on the marketplace and the plugin.
- A check that the plugin version matches the Release Please manifest.
- Tests for the bundled scripts in `tests/`.
- Markdown lint.
- A check that the pull request title uses the commit message format.

To run the validation locally:

```bash
claude plugin validate .
claude plugin validate ./plugins/draftglider
python3 -m unittest discover -s tests -v
```

## Releases

1. After each merge to `main`, Release Please opens or updates a release pull request. This pull request updates `CHANGELOG.md` and the version.
2. When you merge the release pull request, Release Please makes a `vX.Y.Z` tag and a GitHub release. Users get the new version the next time they update the marketplace.

The Release Please settings are in `.github/release-please/`.
