from pathlib import Path

import pytest

from backend.security.paths import PathDecision, check_path


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "project"
    (root / "src").mkdir(parents=True)
    return root


def test_file_inside_workspace_is_allowed(workspace):
    target = workspace / "src" / "main.py"
    target.write_text("x")
    result = check_path(str(target), str(workspace))
    assert result.allowed is True


def test_traversal_outside_workspace_is_denied(workspace):
    escape = str(workspace / ".." / "outside.txt")
    result = check_path(escape, str(workspace))
    assert result.allowed is False
    assert "outside" in result.reason.lower()


def test_absolute_path_outside_workspace_is_denied(workspace, tmp_path):
    outside = tmp_path / "elsewhere" / "file.txt"
    result = check_path(str(outside), str(workspace))
    assert result.allowed is False


@pytest.mark.parametrize(
    "name",
    [".env", ".env.local", "server.pem", "id_rsa", "credentials.json", "secrets.yaml"],
)
def test_credential_files_are_denied_inside_workspace(workspace, name):
    target = workspace / name
    target.write_text("x")
    result = check_path(str(target), str(workspace))
    assert result.allowed is False
    assert "credential" in result.reason.lower()


def test_symlink_pointing_outside_is_denied(workspace, tmp_path):
    outside = tmp_path / "secret_dir"
    outside.mkdir()
    link = workspace / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation needs Developer Mode or admin rights on Windows")
    result = check_path(str(link / "file.txt"), str(workspace))
    assert result.allowed is False


def test_workspace_root_itself_is_allowed(workspace):
    result = check_path(str(workspace), str(workspace))
    assert result.allowed is True