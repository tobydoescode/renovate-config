"""Checks that hold for every preset, and that the repo's references stay in step.

Renovate's validator checks each file on its own. It does not notice a preset that was
renamed or moved while the README, another preset, or the validator's own file pattern
still point at the old place. These tests do.
"""

import json
import re

import pytest

from conftest import REPO, REPO_ROOT, load_preset, preset_names, renovate_files

README = (REPO_ROOT / "README.md").read_text()

# A reference to a preset in this repo, as written in an "extends" entry or in the README.
REFERENCE = re.compile(rf"github>{re.escape(REPO)}[^\s\"'`|)]*")


def referenced_file(reference: str) -> str:
    """The file a reference to this repo resolves to, by Renovate's naming rules."""
    target = reference.removeprefix(f"github>{REPO}").split("#")[0]
    if target.startswith("//"):
        return f"{target[2:]}.json"
    if target.startswith(":"):
        return f"{target[1:]}.json"
    return "default.json"


def test_there_are_presets():
    # Guards every parametrised test below against passing on an empty list.
    assert preset_names()


@pytest.mark.parametrize("name", preset_names())
def test_preset_has_schema_and_description(name):
    preset = load_preset(name)

    assert preset["$schema"] == "https://docs.renovatebot.com/renovate-schema.json"
    assert preset.get("description", "").strip()


@pytest.mark.parametrize("name", preset_names())
def test_preset_is_listed_in_readme(name):
    assert f"`github>{REPO}//presets/{name}`" in README


def test_readme_references_resolve():
    # A reference holding a <placeholder> is an illustration, not a real preset.
    references = [ref for ref in REFERENCE.findall(README) if "<" not in ref]

    assert references
    for reference in references:
        assert (REPO_ROOT / referenced_file(reference)).is_file(), reference


@pytest.mark.parametrize("path", renovate_files(), ids=str)
def test_extends_references_resolve(path):
    config = json.loads((REPO_ROOT / path).read_text())

    for reference in config.get("extends", []):
        if reference.startswith(f"github>{REPO}"):
            target = REPO_ROOT / referenced_file(reference)
        elif reference.startswith(("./", "../")):
            target = (REPO_ROOT / path).parent / f"{reference}.json"
        elif reference.startswith("/"):
            target = REPO_ROOT / f"{reference[1:]}.json"
        else:
            continue  # one of Renovate's own presets, such as config:recommended
        assert target.is_file(), f"{path} extends {reference}"


def test_validator_hook_covers_every_renovate_file():
    # The hook only validates files its pattern matches. A preset outside the pattern
    # would never be checked, and nothing would say so.
    hook_config = (REPO_ROOT / ".pre-commit-config.yaml").read_text()
    patterns = re.findall(r"^\s+files: (.+)$", hook_config, flags=re.MULTILINE)
    assert len(patterns) == 1
    pattern = re.compile(patterns[0])

    for path in renovate_files():
        assert pattern.search(path.as_posix()), path
    # Other JSON is not Renovate config: the validator would reject it.
    assert not pattern.search("package.json")


def test_default_automerges_only_patch_updates():
    # Every repository inherits this. Minor and major updates are meant to wait for review.
    rules = load_preset("default")["packageRules"]
    automerged = [rule for rule in rules if rule.get("automerge")]

    assert automerged
    for rule in automerged:
        assert rule["matchUpdateTypes"] == ["patch"]
    assert "automerge" not in load_preset("default")


def test_default_never_automerges_a_release_the_moment_it_is_published():
    # Automerge has no reviewer, so the release age is the only thing between a bad or
    # hijacked release and main. Any rule that automerges must also make it wait.
    rules = load_preset("default")["packageRules"]

    for rule in rules:
        if rule.get("automerge"):
            assert "minimumReleaseAge" in rule, rule
