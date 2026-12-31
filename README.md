# renovate-config

Shared [Renovate](https://docs.renovatebot.com/) presets for `tobydoescode` repositories. A
repository extends the presets it wants and keeps only what is specific to it in its own
`renovate.json`.

## Presets

| Preset | Reference | What it does |
|---|---|---|
| `default` | `github>tobydoescode/renovate-config//presets/default` | Renovate's `config:recommended`, PRs assigned to `tobydoescode`, patch updates automerged, minor updates held 7 days and major updates 30 days, neither automerged. |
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

Renovate reads a preset from this repository's default branch each time it runs, so a change
merged here reaches every repository on its next run. Nothing is released or tagged.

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

Neither check can tell whether a valid rule does what was intended. That only shows when
Renovate runs. This repository extends its own presets, so a preset that breaks or stops
resolving raises a config error here first.
