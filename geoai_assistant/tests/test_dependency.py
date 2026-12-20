"""Tests for the QGIS-aware OpenAI dependency bootstrap."""

import sys
from pathlib import Path

from geoai_assistant.dependency import (
    ensure_user_site_on_path,
    install_command,
    manual_install_command,
    openai_available,
    python_executable,
)


def test_openai_is_detected_in_dev_environment():
    assert openai_available() is True


def test_install_command_uses_python_not_qgis_launcher():
    executable = python_executable()
    assert executable is not None
    assert executable.name.lower().startswith("python")
    command = install_command()
    assert command[1:4] == ["-m", "pip", "install"]
    assert command[-1] == "openai>=1.0"
    assert "sys.executable" not in " ".join(command)


def test_manual_command_is_copyable():
    command = manual_install_command()
    assert "pip install" in command
    assert "openai>=1.0" in command


def test_user_site_is_added_without_duplicates():
    before = list(sys.path)
    ensure_user_site_on_path()
    ensure_user_site_on_path()
    assert len([entry for entry in sys.path if entry]) == len(set(entry for entry in sys.path if entry))
    sys.path[:] = before


def test_candidate_never_returns_qgis_binary():
    executable = python_executable()
    if executable is not None:
        assert Path(executable).name.lower().startswith("python")
