import copy
from concurrent.futures import ThreadPoolExecutor

import pytest

from omniresearch.pipeline import ResearchPipeline
from omniresearch.store import ArtifactStore


@pytest.mark.load
def test_five_parallel_runs(spec_factory, valid_context, tmp_path, pipeline_factory):
    def run_one(index):
        context = copy.deepcopy(valid_context)
        context["export_formats"] = ["md", "tex"]
        result = pipeline_factory(ArtifactStore(tmp_path), context).run(
            spec_factory(run_id=f"load-{index}")
        )
        return result["status"]

    with ThreadPoolExecutor(max_workers=5) as executor:
        statuses = list(executor.map(run_one, range(5)))
    assert statuses == ["done"] * 5
    for index in range(5):
        assert (tmp_path / f"load-{index}" / "run_manifest.json").exists()
