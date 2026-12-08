"""Exercise the real server-side install-controlroom.sh PATH-stanza logic.

Runs the script against a throwaway $HOME. Covers the plain account
(stanza appended to ~/.bash_profile) and the mu2edaq-bootstrap managed
account (stub left untouched, stanza written to ~/.mu2edaq/local/env.sh).
"""

import os
import shutil
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER_DIR = os.path.join(REPO_ROOT, "server")
MARK_BEGIN = "# >>> mu2edaq-controlroom >>>"
PATH_LINE = 'export PATH="$HOME/controlroom/bin:$PATH"'
STUB = (
    "# Managed by mu2edaq-bootstrap (stub API 1). "
    "Do not edit: put changes in ~/.mu2edaq/local/\n"
    '[ -f "$HOME/.bashrc" ] && . "$HOME/.bashrc"\n'
)

pytestmark = pytest.mark.skipif(shutil.which("bash") is None,
                                reason="bash not available")


@pytest.fixture
def payload(tmp_path):
    """The payload directory crs-remote ships: server/ plus the configs."""
    d = tmp_path / "payload"
    shutil.copytree(SERVER_DIR, d)
    for fname in ("controlroom.yaml", "apps.yaml"):
        shutil.copy(os.path.join(REPO_ROOT, "config", fname), d / fname)
    return d


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


def _install(payload, home):
    env = {
        "HOME": str(home),
        # python3 inside the script must be the test interpreter.
        "PATH": os.path.dirname(sys.executable) + os.pathsep
                + os.environ.get("PATH", "/usr/bin:/bin"),
    }
    result = subprocess.run(
        ["bash", str(payload / "install-controlroom.sh")],
        env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def test_plain_account_appends_block_to_bash_profile(payload, home):
    _install(payload, home)
    _install(payload, home)
    text = (home / ".bash_profile").read_text()
    assert text.count(MARK_BEGIN) == 1
    assert PATH_LINE in text
    assert not (home / ".mu2edaq").exists()


def test_bootstrap_managed_account_uses_local_env(payload, home):
    (home / ".bash_profile").write_text(STUB)
    result = _install(payload, home)
    _install(payload, home)
    assert (home / ".bash_profile").read_text() == STUB
    env_sh = home / ".mu2edaq" / "local" / "env.sh"
    text = env_sh.read_text()
    assert text.count(MARK_BEGIN) == 1
    assert PATH_LINE in text
    assert "managed by mu2edaq-bootstrap" in result.stdout


def test_bootstrap_managed_account_keeps_existing_local_env(payload, home):
    (home / ".bash_profile").write_text(STUB)
    env_sh = home / ".mu2edaq" / "local" / "env.sh"
    env_sh.parent.mkdir(parents=True)
    env_sh.write_text("export FOO=bar\n")
    _install(payload, home)
    text = env_sh.read_text()
    assert text.startswith("export FOO=bar\n")
    assert text.count(MARK_BEGIN) == 1
