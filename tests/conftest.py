"""Shared helpers for the preset tests."""

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PRESETS_DIR = REPO_ROOT / "presets"
REPO = "tobydoescode/renovate-config"


def preset_names() -> list[str]:
    return sorted(path.stem for path in PRESETS_DIR.glob("*.json"))


def load_preset(name: str) -> dict:
    return json.loads((PRESETS_DIR / f"{name}.json").read_text())


def json_files() -> list[Path]:
    """Every JSON file in the repo, relative to its root, outside tool directories."""
    skipped = {".git", ".venv", "node_modules"}
    return sorted(
        path.relative_to(REPO_ROOT)
        for path in REPO_ROOT.rglob("*.json")
        if not skipped & set(path.relative_to(REPO_ROOT).parts)
    )


def python_regex(pattern: str) -> re.Pattern[str]:
    """Compile a Renovate matchString with Python's engine.

    Renovate writes named groups as (?<name>...), Python as (?P<name>...). The engines are
    close but not identical, so this proves the pattern's logic, not Renovate's own run.
    """
    return re.compile(re.sub(r"\(\?<(?![=!])", "(?P<", pattern))
