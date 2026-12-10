"""A failed attestation must stop `release.yml` from publishing the release."""

from factory._vendor import yaml

from .conftest import ROOT

WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"


def _steps():
    return yaml.safe_load(WORKFLOW.read_text())["jobs"]["release"]["steps"]


def _index(steps, name):
    return next(i for i, s in enumerate(steps) if s.get("name") == name)


def test_attest_step_is_not_best_effort():
    steps = _steps()
    attest = steps[_index(steps, "Attest the source archive")]
    assert "continue-on-error" not in attest


def test_publish_is_success_gated_and_after_attest():
    steps = _steps()
    attest_i = _index(steps, "Attest the source archive")
    publish_i = _index(steps, "Publish the release")
    assert publish_i > attest_i
    condition = steps[publish_i]["if"]
    assert "always()" not in condition and "failure()" not in condition
    assert "continue-on-error" not in steps[publish_i]
    # No job-level override either, so a failed attest skips publish.
    assert "if" not in yaml.safe_load(WORKFLOW.read_text())["jobs"]["release"]
