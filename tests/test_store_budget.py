import hashlib

import pytest

from omniresearch.budget import BudgetExceeded, BudgetTracker
from omniresearch.store import ArtifactStore


def test_artifact_store_writes_manifest_and_hash(tmp_path):
    store = ArtifactStore(tmp_path)
    store.init_run("run-1")
    artifact = store.write_artifact("run-1", "manuscript/paper.md", "hello", "S10")
    assert artifact["sha256"] == hashlib.sha256(b"hello").hexdigest()
    manifest = store.read_manifest("run-1")
    assert manifest["artifacts"][0]["path"] == "manuscript/paper.md"
    store.mark_stage("run-1", "S10", "done")
    assert store.read_manifest("run-1")["stages"]["S10"]["status"] == "done"


def test_artifact_store_upserts_rewritten_artifacts(tmp_path):
    store = ArtifactStore(tmp_path)
    store.init_run("run-1")
    store.write_artifact("run-1", "manuscript/paper.tex", "old", "S10", "tex")
    store.write_artifact("run-1", "manuscript/paper.tex", "new", "S13", "tex")

    manifest = store.read_manifest("run-1")
    assert len(manifest["artifacts"]) == 1
    artifact = manifest["artifacts"][0]
    assert artifact["sha256"] == hashlib.sha256(b"new").hexdigest()
    assert artifact["produced_by_stage"] == "S13"
    assert artifact["size"] == 3

    target = tmp_path / "run-1" / "manuscript" / "paper.tex"
    target.write_bytes(b"registered")
    store.register_artifact("run-1", "manuscript/paper.tex", "S14", "tex")
    manifest = store.read_manifest("run-1")
    assert len(manifest["artifacts"]) == 1
    assert manifest["artifacts"][0]["sha256"] == hashlib.sha256(b"registered").hexdigest()


def test_artifact_store_rejects_path_traversal(tmp_path):
    store = ArtifactStore(tmp_path)
    store.init_run("run-1")
    with pytest.raises(ValueError):
        store.write_artifact("run-1", "../escape.txt", "bad", "S10")
    with pytest.raises(ValueError):
        store._run_dir("../bad")


def test_budget_tracker_enforces_hard_stop():
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    tracker.record(0.25, 40)
    assert tracker.remaining_usd == pytest.approx(0.75)
    assert tracker.remaining_tokens == 60
    with pytest.raises(BudgetExceeded):
        tracker.record(0.8, 70)
    assert tracker.spent_usd == pytest.approx(0.25)
    assert tracker.spent_tokens == 40
