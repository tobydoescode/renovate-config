# renovate-config

Shared [Renovate](https://docs.renovatebot.com/) presets for `tobydoescode` repositories. A
repository extends the presets it wants and keeps only what is specific to it in its own
`renovate.json`.

## Presets

| Preset | Reference | What it does |
|---|---|---|
| `default` | `github>tobydoescode/renovate-config//presets/default` | Renovate's `config:recommended`, PRs assigned to `tobydoescode`, patch updates automerged once 2 days old, minor updates held 2 days and major updates 30 days, neither automerged. Releases of `tobydoescode` repositories automerge up to minor, with no wait. Commit types: `ci` for GitHub Actions updates, `chore` for hook, preset and submodule updates. Git submodules and pre-commit hook revisions are updated. Test directories are scanned (Renovate's recommended config ignores them); fixture directories are not. Commits by the GitHub Actions bot on a Renovate branch, such as a lockfile refresh, do not stop Renovate updating it. |
| `python` | `github>tobydoescode/renovate-config//presets/python` | Tracks `requires-python` in the root `pyproject.toml`, and groups every dependency named `python` (`.python-version`, `.tool-versions`, `requires-python`, Docker images) into one PR. |

`python` is an add-on. It does not include `default`, so a Python project lists both.

The presets live in `presets/`, so each is referenced by its path. A reference that names
only the repository, with no path, does not work: Renovate looks for a `default.json` at the
repository root, and there is none here.

## Usage

Most repositories:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": ["github>tobydoescode/renovate-config//presets/default"]
}
```

A Python project:

```json
{
  "$schema": "https://docs.renovatebot.com/renovate-schema.json",
  "extends": [
    "github>tobydoescode/renovate-config//presets/default",
    "github>tobydoescode/renovate-config//presets/python"
  ]
}
```

Written like this, Renovate reads the preset from this repository's default branch each time
it runs, so a change merged here reaches every repository on its next run.

### Pinning to a release

Add `#` and a release tag to read the preset as it was at that release:

```json
{
  "extends": ["github>tobydoescode/renovate-config//presets/default#v0.4.0"]
}
```

A pinned repository only changes when its pin does. Renovate raises a PR to move the pin when
a new release appears, so each change here arrives as a reviewable PR in each repository
instead of everywhere at once.

## Tracking a version no manager reads

Renovate only updates versions it has a manager for. A tool version in a workflow `env`
block, an action input default, a Taskfile variable or a shell script is invisible to it. The
`default` preset fixes that with one convention: put a comment on the line above the version.

```yaml
env:
  # renovate: datasource=github-releases depName=rhysd/actionlint extractVersion=^v(?<version>.+)$
  ACTIONLINT_VERSION: "1.7.12"
```

- `datasource` and `depName` are required. Optional fields follow in this order:
  `packageName`, `versioning`, `extractVersion`.
- The line below must be an assignment whose value is the version and nothing else:
  `KEY: value`, `KEY=value`, `KEY := value`, `KEY ?= value`, or the same after `ARG`, `ENV` or
  `export`. Quotes are fine.
- The value may be an image reference, in which case the tag is the version:
  `GO_IMAGE: golang:1.26-alpine` with `datasource=docker depName=golang`.
- It is read in workflows and composite actions, `Taskfile.yml`, `Makefile` and `*.mk`,
  `*.sh`, `Dockerfile*` and `build.yaml`.

A version buried in a command has to move to its own line first. Instead of
`go install example.com/tool@v1.2.3`, set `TOOL_VERSION: v1.2.3` with the comment above it and
use the variable in the command.

## Overriding a preset

Renovate applies `extends` first, in order, then the repository's own config on top.

- `packageRules` and `customManagers` are added after the preset's. Where two rules match the
  same update, the later one wins, so a repository's own rule beats a preset's.
- Other options, such as `assignees`, replace the preset's value.

For example, to keep the default but review patch updates too:

```json
{
  "extends": ["github>tobydoescode/renovate-config//presets/default"],
  "packageRules": [
    {
      "matchUpdateTypes": ["patch"],
      "automerge": false
    }
  ]
}
```

## Adding a preset

A preset is a JSON file in `presets/`, named after what it is for: `presets/<name>.json` is
referenced as `github>tobydoescode/renovate-config//presets/<name>`. A preset can extend other
presets, to any depth; one in this repository is written as a relative path, such as
`./default`.

Put something here once more than one repository needs it. Config that only one repository
uses stays in that repository.

A new preset needs a `description`, a row in the table above, and, if it has custom managers,
sample text in `tests/test_custom_managers.py`. The tests fail without them.

## Development

Two checks, both run by CI on every pull request and on `main`:

```bash
make test                                     # pytest, needs uv
uv run --locked pre-commit run --all-files    # Renovate's own validator
```

- **`make test`** runs each custom manager's pattern over sample text, and checks that the
  README, the presets and the validator's file pattern all point at files that exist. The
  patterns run on Python's regex engine, which is close to Renovate's but not the same.
- **The validator** is Renovate's `renovate-config-validator`, as a
  [pre-commit](https://pre-commit.com/) hook from
  [tobydoescode/pre-commit-config](https://github.com/tobydoescode/pre-commit-config). The
  first run downloads Node and Renovate into pre-commit's cache, which is large and takes
  about half a minute. `uv run pre-commit install` runs it on every commit.

## Releases

The `release` workflow cuts releases; tags are never made by hand. On every push to `main`,
once the tests pass, [semantic-release](https://semantic-release.gitbook.io/) reads the
Conventional Commit messages since the last tag and, if any warrant it, tags a new version and
creates a GitHub Release:

- `fix:` or `perf:` gives a patch release (`v0.1.0` to `v0.1.1`)
- `feat:` gives a minor release (`v0.1.0` to `v0.2.0`)
- a `!` after the type or a `BREAKING CHANGE:` footer gives a major release (`v0.1.0` to
  `v1.0.0`)
- `docs:`, `style:`, `refactor:`, `test:`, `build:`, `ci:` and `chore:` give none

So a commit that changes what a preset does must be a `fix:` or a `feat:`. Under any other
type it is not released, and repositories pinned to a release never receive it.

Versions start at `v0.1.0`. The `v0.0.0` tag on the first commit is only the baseline
semantic-release counts from.

Neither check above can tell whether a valid rule does what was intended. That only shows when
Renovate runs. This repository extends its own presets, so a preset that breaks or stops
resolving raises a config error here first.
