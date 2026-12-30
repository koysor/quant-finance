"""docker/deploy.sh: what it runs on the server, with every command stubbed."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "docker" / "deploy.sh"
REPO = "quant-finance"
APPS = 4

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="runs on Linux")

# Records each call, and fails the ones whose text contains $FAIL_ON
STUB = """#!/bin/sh
call="$(basename "$0") $*"
echo "$call tag=${IMAGE_TAG:-}" >> "$CALLS"
if [ -n "${FAIL_ON:-}" ]; then
  case "$call" in *"$FAIL_ON"*) exit 1 ;; esac
fi
case "$call" in
  "git rev-parse"*) echo previous-commit ;;
  *" ps -q "*) echo container ;;
  "docker inspect"*) echo image-id ;;
esac
"""


@pytest.fixture
def run(tmp_path):
    """Run one of the script's commands; return its result and what it called."""
    stubs = tmp_path / "bin"
    stubs.mkdir()
    for name in ("docker", "docker-compose", "git", "curl", "sudo", "flock", "sleep"):
        (stubs / name).write_text(STUB)
        (stubs / name).chmod(0o755)
    (tmp_path / REPO / "docker").mkdir(parents=True)
    calls = tmp_path / "calls"

    def invoke(command, sha="new-commit", fail_on=""):
        calls.write_text("")
        result = subprocess.run(
            ["bash", str(SCRIPT), command, sha],
            env={
                "HOME": str(tmp_path),
                "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
                "CALLS": str(calls),
                "FAIL_ON": fail_on,
            },
            capture_output=True,
            text=True,
        )
        return result, calls.read_text().splitlines()

    return invoke


def position(calls, text):
    return next(i for i, call in enumerate(calls) if text in call)


def test_new_images_are_pulled_before_containers_change(run):
    result, calls = run("deploy")
    assert result.returncode == 0, result.stderr
    assert sum(call.startswith("docker pull ghcr.io") for call in calls) == APPS
    assert position(calls, "docker pull") < position(calls, " up -d")
    assert position(calls, "docker tag image-id") < position(calls, "docker pull")


def test_a_failed_pull_leaves_the_containers_alone(run):
    result, calls = run("deploy", fail_on="docker pull")
    assert result.returncode != 0
    assert not any(" up -d" in call for call in calls)
    result, calls = run("rollback")
    assert result.returncode == 0, result.stderr
    assert not any(" up -d" in call for call in calls)


def test_rollback_restores_the_previous_commit_and_images(run):
    run("deploy")
    result, calls = run("rollback")
    assert result.returncode == 0, result.stderr
    assert any(call.startswith("git reset --hard previous-commit") for call in calls)
    ups = [call for call in calls if " up -d" in call]
    assert ups and all(call.endswith("tag=rollback") for call in ups)


def test_a_failed_start_can_be_rolled_back(run):
    result, _ = run("deploy", fail_on=" up -d")
    assert result.returncode != 0
    result, calls = run("rollback")
    assert result.returncode == 0, result.stderr
    assert any(" up -d" in call for call in calls)


def test_rollback_ignores_the_record_of_another_deploy(run):
    run("deploy", sha="older-commit")
    result, calls = run("rollback", sha="new-commit")
    assert result.returncode == 0, result.stderr
    assert not any(call.startswith("git reset") for call in calls)


def test_check_fails_when_an_app_is_unhealthy(run):
    assert run("check")[0].returncode == 0
    assert run("check", fail_on="_stcore/health")[0].returncode != 0


def test_check_asks_each_app_for_the_url_its_image_declares(run):
    _, calls = run("check")
    dockerfiles = sorted(SCRIPT.parent.glob("Dockerfile.*"))
    urls = [
        match.group()
        for dockerfile in dockerfiles
        if (match := re.search(r"http://\S+/_stcore/health", dockerfile.read_text()))
    ]
    assert len(urls) == APPS
    for url in urls:
        assert any(url in call for call in calls), url


def test_unknown_command_is_refused(run):
    assert run("destroy")[0].returncode == 2
