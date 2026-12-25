"""Tests for console script entry points in pyproject.toml (F5.17)."""

from pathlib import Path

import pytest

PYPROJECT = Path(__file__).parent.parent / "pyproject.toml"

EXPECTED_SCRIPTS = {
    "omniresearch": "omniresearch.cli:main",
    "omni-install": "omniresearch.install_cli:main",
    "omni-uninstall": "omniresearch.install_cli:uninstall_main",
    "omni-doctor": "omniresearch.install_cli:doctor_main",
    "omni-registry": "omniresearch.install_cli:registry_main",
    "omni-web": "omniresearch.web_server:main",
}


def parse_scripts():
    text = PYPROJECT.read_text(encoding="utf-8")
    scripts = {}
    in_scripts = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            in_scripts = stripped == "[project.scripts]"
            continue
        if in_scripts and "=" in stripped and not stripped.startswith("#"):
            key, _, value = stripped.partition("=")
            scripts[key.strip()] = value.strip().strip('"')
    return scripts


def test_all_console_scripts_declared():
    scripts = parse_scripts()
    assert scripts == EXPECTED_SCRIPTS


def test_all_entry_points_are_importable_and_callable():
    import importlib

    for target in EXPECTED_SCRIPTS.values():
        module_name, func_name = target.split(":")
        module = importlib.import_module(module_name)
        fn = getattr(module, func_name)
        assert callable(fn), target
