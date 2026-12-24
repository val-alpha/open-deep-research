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
    assert len(tracker.entries) == 1


def test_budget_tracker_records_cost_ledger():
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    tracker.record(0.25, 40, stage="S6", operation="synthesis", cost_basis="test_provider")

    snapshot = tracker.snapshot()
    assert snapshot["entry_count"] == 1
    entry = snapshot["entries"][0]
    assert entry["entry"] == 1
    assert entry["stage"] == "S6"
    assert entry["operation"] == "synthesis"
    assert entry["cost_basis"] == "test_provider"
    assert entry["cost_usd"] == pytest.approx(0.25)
    assert entry["tokens"] == 40
    assert entry["spent_usd_after"] == pytest.approx(0.25)
    assert entry["spent_tokens_after"] == 40
    assert entry["recorded_at"].endswith("+00:00")


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), float("-inf")])
def test_budget_tracker_rejects_non_finite_cost(cost):
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    with pytest.raises(ValueError):
        tracker.record(cost, 1)
    assert tracker.spent_usd == 0
    assert tracker.entries == []


@pytest.mark.parametrize("tokens", [True, 1.5])
def test_budget_tracker_rejects_invalid_token_counts(tokens):
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    with pytest.raises(ValueError):
        tracker.record(0.1, tokens)
    assert tracker.spent_tokens == 0
    assert tracker.entries == []


def test_budget_tracker_rejects_invalid_initial_state():
    with pytest.raises(ValueError):
        BudgetTracker(usd_max=float("nan"), tokens_max=100)
    with pytest.raises(ValueError):
        BudgetTracker(usd_max=1.0, tokens_max=100, spent_tokens=-1)


def test_budget_tracker_allows_exact_decimal_boundary():
    tracker = BudgetTracker(usd_max=0.016, tokens_max=1000)
    for _ in range(16):
        tracker.record(0.001, 10)
    assert tracker.spent_usd == pytest.approx(0.016)
    assert tracker.remaining_usd == pytest.approx(0)
    with pytest.raises(BudgetExceeded, match=r"usd=0\.017/0\.016"):
        tracker.record(0.001, 10)
    assert len(tracker.entries) == 16


def test_budget_tracker_properties_are_read_only():
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    tracker.record(0.25, 40)
    with pytest.raises(AttributeError):
        tracker.spent_usd = 0
    external_entries = tracker.entries
    external_entries.clear()
    assert len(tracker.entries) == 1


def test_budget_tracker_restored_state_has_opening_balance():
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100, spent_usd=0.5, spent_tokens=50)
    assert tracker.snapshot()["entry_count"] == 1
    assert tracker.entries[0]["operation"] == "opening_balance"
    assert tracker.entries[0]["cost_basis"] == "restored_state"


def test_budget_tracker_allow_exceeded_records_actual_spend():
    tracker = BudgetTracker(usd_max=1.0, tokens_max=100)
    with pytest.raises(BudgetExceeded):
        tracker.record(1.5, 120, allow_exceeded=True)
    assert tracker.spent_usd == pytest.approx(1.5)
    assert tracker.spent_tokens == 120
    assert len(tracker.entries) == 1
