"""Run require-ci.yml's own shell step against a stub `gh` that replays run lists.

Each case is a list of polls; the last poll repeats. Only a completed, successful
push run of the default branch, or recovery dispatch on it or on the tag, for the
exact commit may pass.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

WORKFLOW = Path(".github/workflows/require-ci.yml")
SHA = "a" * 40
STUB = """#!/usr/bin/env bash
n=$(cat "$STUB_DIR/n" 2>/dev/null || echo 0); echo $((n + 1)) > "$STUB_DIR/n"
[ -f "$STUB_DIR/$n.json" ] || n=$(cat "$STUB_DIR/last")
[ "$(cat "$STUB_DIR/$n.json")" = error ] && { echo "HTTP 502" >&2; exit 1; }
[ "$1" = api ] && [ "$3" = --jq ] || exit 2
echo "$2" >> "$STUB_DIR/urls"
jq -c "$4" "$STUB_DIR/$n.json"
"""


def run(
    status="completed", conclusion="success", event="push", sha=SHA, branch="main"
):
    return {
        "status": status,
        "conclusion": conclusion,
        "event": event,
        "head_sha": sha,
        "head_branch": branch,
        "html_url": "https://example.test/run",
    }


RUNNING = run("in_progress", None)
FAILED = run(conclusion="failure")
RECOVERY = run(event="workflow_dispatch", branch="v1.0.0")
RECOVERING = run("in_progress", None, "workflow_dispatch", branch="v1.0.0")


def gate(*polls, wait="1", start="0"):
    step = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["require-ci"][
        "steps"
    ][0]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "gh").write_text(STUB, encoding="utf-8")
        (root / "gh").chmod(0o755)
        for i, poll in enumerate(polls):
            body = poll if poll == "error" else json.dumps({"workflow_runs": poll})
            (root / f"{i}.json").write_text(body, encoding="utf-8")
        (root / "last").write_text(str(len(polls) - 1), encoding="utf-8")
        env = os.environ | {
            "PATH": f"{root}{os.pathsep}{os.environ['PATH']}",
            "STUB_DIR": str(root),
            "GITHUB_REPOSITORY": "o/r",
            "GITHUB_SHA": SHA,
            "GITHUB_REF_NAME": "v1.0.0",
            "DEFAULT_BRANCH": "main",
            "GITHUB_STEP_SUMMARY": str(root / "summary"),
            "WORKFLOW": "ci.yml",
            "WAIT_MINUTES": wait,
            "POLL_SECONDS": "0.05",
            "START_SECONDS": start,
        }
        # GitHub's default shell for `run` on Linux when `shell` is unset.
        done = subprocess.run(
            ["bash", "-e", "-c", step["run"]],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        urls = root / "urls"
        return done.returncode, done.stdout, urls.read_text() if urls.exists() else ""


class RequireCi(unittest.TestCase):
    def passes(self, *polls, **kw):
        code, out, urls = gate(*polls, **kw)
        self.assertEqual(code, 0, out)
        return urls

    def fails(self, message, *polls, **kw):
        code, out, _ = gate(*polls, **kw)
        self.assertEqual(code, 1, out)
        self.assertIn(message, out)

    def test_passed_push_run(self):
        urls = self.passes([run()])
        self.assertIn(f"/workflows/ci.yml/runs?head_sha={SHA}", urls)

    def test_waits_for_a_run_in_progress(self):
        self.passes([RUNNING], [RUNNING], [run()])

    def test_run_in_progress_that_then_fails(self):
        self.fails("did not pass", [RUNNING], [FAILED])

    def test_recovery_dispatch_after_a_failed_push_run(self):
        self.passes([FAILED, RECOVERY])

    def test_recovery_dispatch_on_the_default_branch(self):
        self.passes([FAILED, run(event="workflow_dispatch")])

    def test_other_refs_on_the_same_commit_do_not_count(self):
        others = [
            run(branch="feature"),
            run(branch="v1.0.0"),
            run(event="workflow_dispatch", branch="feature"),
            run(branch=None),
            run(event="workflow_dispatch", branch=None),
        ]
        for other in others:
            with self.subTest(event=other["event"], branch=other["head_branch"]):
                self.fails("never ran", [other])
                self.fails("did not pass", [FAILED, other])
                self.fails("did not pass", [RUNNING, other], [FAILED, other])

    def test_waits_for_a_recovery_dispatch(self):
        self.passes([FAILED, RECOVERING], [FAILED, RECOVERY])

    def test_failed_cancelled_and_skipped_runs(self):
        for conclusion in ("failure", "cancelled", "skipped", "timed_out", "neutral"):
            with self.subTest(conclusion):
                self.fails("did not pass", [run(conclusion=conclusion)])

    def test_no_run(self):
        self.fails("never ran", [])

    def test_waits_for_a_late_run(self):
        self.passes([], [], [run()], start="60")

    def test_pull_request_run_does_not_count(self):
        self.fails("never ran", [run(event="pull_request")])

    def test_run_on_another_commit_does_not_count(self):
        self.fails("never ran", [run(sha="b" * 40)])

    def test_unreadable_list_is_retried(self):
        self.passes("error", [run()])

    def test_unreadable_list_fails_at_the_deadline(self):
        self.fails("no passing", "error", wait="0")

    def test_endless_run_fails_at_the_deadline(self):
        self.fails("no passing", [RUNNING], wait="0")


if __name__ == "__main__":
    unittest.main()
