"""Tests for docker/snapshot/run.sh, with docker and aws faked."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "docker" / "snapshot" / "run.sh"

pytestmark = pytest.mark.skipif(
    os.name == "nt" or not shutil.which("bash"), reason="needs a POSIX shell"
)

# Stands in for docker: `run` writes a file as the snapshot would, unless the
# symbol is named in NO_FILE, and exits with 1 if it is named in FAILS
FAKE_DOCKER = """#!/bin/bash
[ "$1" = inspect ] && echo image && exit 0
[ "$1" = rm ] && exit 0
symbol=${!#}
echo "$symbol" >> "$LOG/runs"
if [[ " $NO_FILE " != *" $symbol "* ]]; then
  dir="$SNAPSHOT_HOME/data/options/symbol=${symbol#^}/date=$(TZ=America/New_York date +%F)"
  mkdir -p "$dir" && touch "$dir/1545.parquet"
fi
[[ " $FAILS " != *" $symbol "* ]]
"""

FAKE_AWS = """#!/bin/bash
echo "$*" >> "$LOG/aws"
"""


@pytest.fixture
def run(tmp_path):
    """Run the script and return (exit code, symbols collected, aws calls)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in (("docker", FAKE_DOCKER), ("aws", FAKE_AWS)):
        (bin_dir / name).write_text(body)
        (bin_dir / name).chmod(0o755)

    def lines(name):
        path = tmp_path / name
        return path.read_text().splitlines() if path.exists() else []

    def run(no_file="", fails="", configured=True):
        if configured:
            (tmp_path / "config.env").write_text(
                "S3_BUCKET=bucket\nSNS_TOPIC_ARN=topic\n"  # pragma: allowlist secret
            )
        env = os.environ | {
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "SNAPSHOT_HOME": str(tmp_path),
            "LOG": str(tmp_path),
            "RETRY_DELAY_SECONDS": "0",
            "NO_FILE": no_file,
            "FAILS": fails,
        }
        done = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True)
        return done.returncode, lines("runs"), "\n".join(lines("aws"))

    return run


def test_success_backs_up_without_an_alert(run):
    code, runs, aws = run()

    assert (code, runs) == (0, ["SPY", "^SPX"])
    assert "s3 sync" in aws
    assert "sns publish" not in aws


def test_retries_then_alerts_when_no_file_is_written(run):
    code, runs, aws = run(no_file="SPY", fails="SPY")

    assert (code, runs) == (1, ["SPY", "SPY", "^SPX"])
    assert "SPY: no file written" in aws


def test_alerts_without_retrying_when_nothing_was_traded(run):
    code, runs, aws = run(no_file="SPY ^SPX")

    assert (code, runs) == (1, ["SPY", "^SPX"])
    assert "market holiday" in aws


def test_partial_file_is_kept_and_reported(run):
    code, runs, aws = run(fails="^SPX")

    assert (code, runs) == (1, ["SPY", "^SPX"])
    assert "^SPX: file written but some expiries are missing" in aws


def test_aws_is_not_called_until_it_is_configured(run):
    code, _, aws = run(configured=False)

    assert (code, aws) == (0, "")
