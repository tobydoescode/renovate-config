"""Runs each preset's custom manager patterns over sample text.

A pattern that is valid but captures the wrong thing passes Renovate's validator: the
copies of the requires-python pattern in the repositories read ">=3.14.2" as "14.2".
"""

import pytest

from conftest import load_preset, preset_names, python_regex

# For each preset, one list of samples per custom manager, in the order the preset
# declares them. A sample is (text, expected currentValue), None meaning no match.
SAMPLES = {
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
