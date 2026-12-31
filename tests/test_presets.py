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


OWN_REPOS = ["tobydoescode/**", "https://github.com/tobydoescode/**"]


def default_rules() -> list:
    return load_preset("default")["packageRules"]


def rules_for(manager: str) -> list:
    return [rule for rule in default_rules() if manager in rule.get("matchManagers", [])]


def test_default_automerges_patch_updates_and_the_owners_own_repositories_only():
    # Every repository inherits this. Other people's minor and major updates wait for
    # review; a release of one of the owner's shared repositories is already reviewed.
    automerged = [rule for rule in default_rules() if rule.get("automerge")]

    assert "automerge" not in load_preset("default")
    assert [rule["matchUpdateTypes"] for rule in automerged] == [["patch"], ["patch", "minor"]]
    assert "matchPackageNames" not in automerged[0]
    assert automerged[1]["matchPackageNames"] == OWN_REPOS


def test_own_repository_rule_overrides_the_minor_hold():
    # Later rules win. Placed before the minor rule, this one would lose to it.
    rules = default_rules()
    own = next(i for i, rule in enumerate(rules) if rule.get("matchPackageNames") == OWN_REPOS)
    minor = next(i for i, rule in enumerate(rules) if rule.get("matchUpdateTypes") == ["minor"])

    assert own > minor


def test_major_updates_never_automerge():
    for rule in default_rules():
        if rule.get("automerge"):
            assert "major" not in rule["matchUpdateTypes"], rule


def test_commit_types_say_what_kind_of_change_an_update_is():
    # None of these may be fix or feat: the commit type decides whether a release is cut,
    # and a bump of a pin must not release the repository that holds the pin.
    assert [rule["semanticCommitType"] for rule in rules_for("github-actions")] == ["ci"]
    for manager in ("pre-commit", "renovate-config", "git-submodules"):
        types = [r["semanticCommitType"] for r in rules_for(manager) if "semanticCommitType" in r]
        assert types == ["chore"], manager


def test_submodules_are_updated_and_not_blocked_by_the_release_age():
    # The manager is off unless enabled. A submodule tag has no release date, and by
    # default an update without one never counts as old enough.
    assert load_preset("default")["git-submodules"] == {"enabled": True}
    behaviours = [r["minimumReleaseAgeBehaviour"] for r in rules_for("git-submodules") if "minimumReleaseAgeBehaviour" in r]
    assert behaviours == ["timestamp-optional"]


def test_other_peoples_releases_never_automerge_the_moment_they_are_published():
    # Automerge has no reviewer, so the release age is the only thing between a bad or
    # hijacked release and main. The owner's own repositories are the one exception: their
    # releases are taken at once.
    for rule in default_rules():
        if rule.get("automerge") and rule.get("matchPackageNames") != OWN_REPOS:
            assert rule["minimumReleaseAge"] == "2 days", rule


def test_own_repositories_are_taken_without_waiting():
    (own,) = [rule for rule in default_rules() if rule.get("matchPackageNames") == OWN_REPOS]

    # null switches the wait off. The key must be present to override the 2 days the
    # patch and minor rules set.
    assert "minimumReleaseAge" in own
    assert own["minimumReleaseAge"] is None

RELOCK_BOT = "41898282+github-actions[bot]@users.noreply.github.com"


def test_hook_revisions_are_updated():
    # Renovate's pre-commit manager is off unless enabled, and then no `rev:` in a
    # .pre-commit-config.yaml is ever bumped.
    assert load_preset("default")["pre-commit"] == {"enabled": True}


def test_test_directories_are_not_ignored():
    # config:recommended ignores **/test/** and **/tests/**. A version pinned in a test
    # harness, or an action that lives in a directory called `test`, was then never seen.
    ignored = load_preset("default")["ignorePaths"]

    assert not [path for path in ignored if "test" in path]
    # Setting the option replaces Renovate's list, so the rest of it is repeated here.
    for path in ("**/node_modules/**", "**/vendor/**", "**/examples/**", "**/__fixtures__/**"):
        assert path in ignored
    # Sample data, not dependencies of the repository.
    assert "**/fixtures/**" in ignored


def test_relock_commits_do_not_block_renovates_own_pull_requests():
    # A CI job that commits a refreshed lockfile to Renovate's branch is another author.
    # By default Renovate then treats the PR as hand-edited and stops updating it.
    assert load_preset("default")["gitIgnoredAuthors"] == [RELOCK_BOT]
