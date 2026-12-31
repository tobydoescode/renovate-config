"""Runs each preset's custom manager patterns over sample text.

A pattern that is valid but captures the wrong thing passes Renovate's validator: the
copies of the requires-python pattern in the repositories read ">=3.14.2" as "14.2".
"""

import pytest

from conftest import load_preset, preset_names, python_regex

# For each preset, one list of samples per custom manager, in the order the preset
# declares them. A sample is (text, expected currentValue), None meaning no match.
A = "# renovate: datasource=github-releases depName=owner/tool"
SAMPLES = {
    "default": [
        [
            # YAML: workflow env, an action input default, a Taskfile var, an add-on build file
            (f'{A}\n      TOOL_VERSION: "1.7.12"', "1.7.12"),
            (f"{A}\n    default: v0.70.0", "v0.70.0"),
            ("# renovate: datasource=docker depName=golang\n  GO_IMAGE: golang:1.26-alpine", "1.26-alpine"),
            (
                "# renovate: datasource=docker depName=ghcr.io/org/arch-base\n  aarch64: ghcr.io/org/arch-base:3.23",
                "3.23",
            ),
            # shell, Makefile and Dockerfile assignments
            (f"{A}\nTOOL_VERSION=1.2.3", "1.2.3"),
            ('# renovate: datasource=docker depName=postgres\nDB_IMAGE="postgres:16-alpine"', "16-alpine"),
            (f"{A}\nexport TOOL_VERSION='1.2.3'", "1.2.3"),
            (f"{A}\nTOOL_VERSION := 1.2.3", "1.2.3"),
            (f"{A}\nTOOL_VERSION ?= 1.2.3", "1.2.3"),
            (f"{A}\nARG TOOL_VERSION=3.23", "3.23"),
            (f"{A}\nENV TOOL_VERSION=3.23", "3.23"),
            # the optional fields, in their fixed order
            (f"{A} extractVersion=^v(?<version>.+)$\n  TOOL_VERSION: 1.0.0", "1.0.0"),
            (f"{A} packageName=other/name versioning=semver\nTOOL_VERSION=2.0.0", "2.0.0"),
            # no annotation, or the annotation is not on the line above a value
            ('      TOOL_VERSION: "1.7.12"', None),
            (f"{A}\n      run: echo hello", None),
            ("# a comment about renovate: nothing to see\nTOOL_VERSION=1.2.3", None),
        ],
    ],
    "python": [
        [
            ('requires-python = ">=3.14"', "3.14"),
            ('requires-python = ">=3.14.2"', "3.14.2"),
            ('requires-python = "~=3.13.0"', "3.13.0"),
            ('requires-python=">=3.14"', "3.14"),
            ("requires-python = '>=3.14'", None),
            ("# target-version is inferred from project.requires-python -- do not set it", None),
        ],
    ],
}


def managers(name: str) -> list[dict]:
    return load_preset(name).get("customManagers", [])


def cases():
    return list(_cases())


def _cases():
    for name, per_manager in SAMPLES.items():
        for index, samples in enumerate(per_manager):
            for text, expected in samples:
                yield pytest.param(name, index, text, expected, id=f"{name}[{index}] {text}")


@pytest.mark.parametrize("name", preset_names())
def test_every_custom_manager_has_samples(name):
    assert len(SAMPLES.get(name, [])) == len(managers(name))


@pytest.mark.parametrize(("name", "index", "text", "expected"), cases())
def test_pattern_captures_current_value(name, index, text, expected):
    (pattern,) = managers(name)[index]["matchStrings"]

    match = python_regex(pattern).search(text)

    assert (match["currentValue"] if match else None) == expected


def test_requires_python_is_found_once_in_a_pyproject():
    pyproject = (
        "[project]\n"
        'name = "example"\n'
        'requires-python = ">=3.14"\n'
        'dependencies = ["requests>=2.31"]\n'
        "\n"
        "[tool.ruff]\n"
        "# target-version is inferred from project.requires-python -- do not set it here\n"
    )
    (pattern,) = managers("python")[0]["matchStrings"]

    matches = [m["currentValue"] for m in python_regex(pattern).finditer(pyproject)]

    assert matches == ["3.14"]


def test_requires_python_is_tracked_in_the_root_pyproject_only():
    (file_pattern,) = managers("python")[0]["managerFilePatterns"]
    pattern = python_regex(file_pattern.strip("/"))

    assert pattern.search("pyproject.toml")
    assert not pattern.search("packages/api/pyproject.toml")


def test_requires_python_joins_the_python_group():
    # The group rule matches by depName. A rule matching packageName misses managers
    # that give Python another package name: asdf calls it python/cpython.
    preset = load_preset("python")
    (group,) = [rule for rule in preset["packageRules"] if rule.get("groupName") == "python"]

    assert "matchPackageNames" not in group
    assert managers("python")[0]["depNameTemplate"] in group["matchDepNames"]


ANNOTATED = 0  # index of the annotated-version manager in the default preset


def test_annotation_fields_are_captured():
    (pattern,) = managers("default")[ANNOTATED]["matchStrings"]
    text = (
        "# renovate: datasource=github-releases depName=rhysd/actionlint packageName=rhysd/actionlint"
        " versioning=semver extractVersion=^v(?<version>.+)$\n"
        '      ACTIONLINT_VERSION: "1.7.12"\n'
    )

    match = python_regex(pattern).search(text)

    assert match.groupdict() == {
        "datasource": "github-releases",
        "depName": "rhysd/actionlint",
        "packageName": "rhysd/actionlint",
        "versioning": "semver",
        "extractVersion": "^v(?<version>.+)$",
        "currentValue": "1.7.12",
    }


def test_each_annotation_in_a_file_is_found_with_its_own_value():
    (pattern,) = managers("default")[ANNOTATED]["matchStrings"]
    text = (
        "env:\n"
        "  # renovate: datasource=github-releases depName=a/one\n"
        "  ONE_VERSION: 1.0.0\n"
        "  UNTRACKED: 9.9.9\n"
        "  # renovate: datasource=docker depName=two\n"
        "  TWO_IMAGE: two:2.0.0\n"
    )

    found = {m["depName"]: m["currentValue"] for m in python_regex(pattern).finditer(text)}

    assert found == {"a/one": "1.0.0", "two": "2.0.0"}


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (".github/workflows/ci.yml", True),
        (".github/actions/test/action.yaml", True),
        ("deploy/action.yml", True),
        ("Taskfile.yml", True),
        ("apps/api/Taskfile.yaml", True),
        ("Makefile", True),
        ("mk/git.mk", True),
        ("scripts/image-smoke.sh", True),
        ("Dockerfile", True),
        ("docker/Dockerfile.dev", True),
        ("build.yaml", True),
        ("README.md", False),
        ("pyproject.toml", False),
        ("docs/notes.yaml", False),
        ("src/build.yaml.tmpl", False),
    ],
)
def test_annotations_are_read_from_the_expected_files(path, expected):
    patterns = managers("default")[ANNOTATED]["managerFilePatterns"]

    # Renovate writes a regular expression file pattern between slashes.
    matched = any(python_regex(pattern[1:-1]).search(path) for pattern in patterns)

    assert matched is expected
