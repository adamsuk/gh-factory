"""Fixture tests for .github/workflows/test-assertions.yml."""

import json
import os
import stat
import subprocess

from factory._vendor import yaml

from .conftest import ROOT

WORKFLOW = ROOT / ".github" / "workflows" / "test-assertions.yml"

FAKE_GH = """#!/bin/sh
printf '%s' "$FAKE_FILES"
"""


def _run_step():
    wf = yaml.safe_load(WORKFLOW.read_text())
    step = next(s for s in wf["jobs"]["test-assertions"]["steps"] if "run" in s)
    return step["run"]


def _check(tmp_path, files, labels="[]"):
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "PR": "1",
        "REPO": "o/r",
        "LABELS": labels,
        "ALLOW_LABEL": "allow-test-change",
        "FAKE_FILES": json.dumps(files),
    }
    return subprocess.run(["bash", "-c", _run_step()], env=env, capture_output=True, text=True)


def test_new_test_file_passes(tmp_path):
    r = _check(tmp_path, [{"filename": "tests/test_new.py", "status": "added", "patch": "+def test_x(): pass"}])
    assert r.returncode == 0, r.stdout + r.stderr


def test_new_test_added_to_existing_file_passes(tmp_path):
    patch = "@@ -1,1 +1,3 @@\n def test_a(): pass\n+\n+def test_b(): pass"
    r = _check(tmp_path, [{"filename": "tests/test_a.py", "status": "modified", "patch": patch}])
    assert r.returncode == 0, r.stdout + r.stderr


def test_deleted_test_file_fails(tmp_path):
    r = _check(tmp_path, [{"filename": "tests/test_a.py", "status": "removed"}])
    assert r.returncode == 1
    assert "deleted test file tests/test_a.py" in r.stdout


def test_skipped_existing_test_fails(tmp_path):
    patch = "@@ -1,2 +1,3 @@\n+@pytest.mark.skip(reason='flaky')\n def test_a():\n     assert 1"
    r = _check(tmp_path, [{"filename": "tests/test_a.py", "status": "modified", "patch": patch}])
    assert r.returncode == 1
    assert "skip marker added in tests/test_a.py" in r.stdout


def test_moving_test_out_of_tests_fails(tmp_path):
    f = {"filename": "old/a.py", "previous_filename": "tests/test_a.py", "status": "renamed"}
    assert _check(tmp_path, [f]).returncode == 1


def test_deleting_non_test_file_passes(tmp_path):
    assert _check(tmp_path, [{"filename": "src/a.py", "status": "removed"}]).returncode == 0


def test_allow_label_skips_check(tmp_path):
    r = _check(tmp_path, [{"filename": "tests/test_a.py", "status": "removed"}], labels='["allow-test-change"]')
    assert r.returncode == 0
