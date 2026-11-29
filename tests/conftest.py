import json
import os
import stat
import subprocess
from pathlib import Path

import pytest

from prreview.review import Config

FAKE = Path(__file__).with_name("fake_claude.py")


def run(cwd, *args):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"})


class Repo:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir(parents=True, exist_ok=True)
        run(path, "init", "-q", "-b", "main")

    def write(self, rel: str, content):
        p = self.path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            p.write_bytes(content)
        else:
            p.write_text(content)

    def commit(self, msg: str):
        run(self.path, "add", "-A")
        run(self.path, "commit", "-q", "--allow-empty", "-m", msg)

    def branch(self, name: str):
        run(self.path, "checkout", "-q", "-b", name)

    def checkout(self, name: str):
        run(self.path, "checkout", "-q", name)


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path / "repo")


@pytest.fixture(autouse=True)
def _fake_claude(tmp_path, monkeypatch):
    FAKE.chmod(FAKE.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(tmp_path / "calls"))
    monkeypatch.setenv("FAKE_CLAUDE_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("FAKE_CLAUDE_MODE", "ok")
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_" + "A" * 36)       # must never reach the model process
    monkeypatch.setenv("JIRA_API_TOKEN", "should-not-leak")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.fixture
def cfg():
    return Config(claude_bin=str(FAKE), retries=1, backoff_s=0, timeout_s=10, parallel=1,
                  env_passthrough=["FAKE_CLAUDE_*"])


def calls(tmp_path):
    d = tmp_path / "calls"
    if not d.exists():
        return []
    return [json.loads(p.read_text()) for p in sorted(d.iterdir())]
