"""Artifact storage with path traversal protection and SHA-256 manifests."""

import hashlib
import json
import re
from pathlib import Path
from typing import Any


def _upsert_artifact(manifest: dict[str, Any], artifact: dict[str, Any]) -> None:
    artifacts = manifest.setdefault("artifacts", [])
    artifacts[:] = [item for item in artifacts if item.get("path") != artifact["path"]]
    artifacts.append(artifact)


class ArtifactStore:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _run_dir(self, run_id: str) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
            raise ValueError("run_id contains unsupported characters")
        run_dir = (self.root / run_id).resolve()
        if self.root not in run_dir.parents:
            raise ValueError("run directory escapes artifact root")
        run_dir.mkdir(parents=True, exist_ok=True)
        return run_dir

    def init_run(self, run_id: str) -> dict[str, Any]:
        run_dir = self._run_dir(run_id)
        manifest = {"run_id": run_id, "artifacts": [], "stages": {}}
        (run_dir / "run_manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return manifest

    def write_artifact(
        self,
        run_id: str,
        relative_path: str,
        content: str | bytes,
        produced_by_stage: str,
        kind: str = "text",
    ) -> dict[str, Any]:
        path = Path(relative_path)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("artifact path must be relative and cannot contain ..")
        run_dir = self._run_dir(run_id)
        target = (run_dir / path).resolve()
        if self.root not in target.parents:
            raise ValueError("artifact path escapes artifact root")
        if target.name == "run_manifest.json":
            raise ValueError("run_manifest.json is managed by the store")
        data = content.encode("utf-8") if isinstance(content, str) else bytes(content)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        manifest_path = run_dir / "run_manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            manifest = {"run_id": run_id, "artifacts": [], "stages": {}}
        artifact = {
            "path": path.as_posix(),
            "kind": kind,
            "produced_by_stage": produced_by_stage,
            "sha256": digest,
            "size": len(data),
        }
        _upsert_artifact(manifest, artifact)
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return artifact

    def register_artifact(
        self,
        run_id: str,
        relative_path: str,
        produced_by_stage: str,
        kind: str,
    ) -> dict[str, Any]:
        path = Path(relative_path)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("artifact path must be relative and cannot contain ..")
        run_dir = self._run_dir(run_id)
        target = (run_dir / path).resolve()
        if self.root not in target.parents or not target.is_file():
            raise ValueError("artifact does not exist inside the run directory")
        data = target.read_bytes()
        manifest_path = run_dir / "run_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {"run_id": run_id, "artifacts": [], "stages": {}}
        artifact = {
            "path": path.as_posix(),
            "kind": kind,
            "produced_by_stage": produced_by_stage,
            "sha256": hashlib.sha256(data).hexdigest(),
            "size": len(data),
        }
        _upsert_artifact(manifest, artifact)
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return artifact

    def read_manifest(self, run_id: str) -> dict[str, Any]:
        manifest_path = self._run_dir(run_id) / "run_manifest.json"
        if not manifest_path.exists():
            raise FileNotFoundError(manifest_path)
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    def mark_stage(self, run_id: str, stage: str, status: str, error: str | None = None) -> None:
        if status not in {"done", "failed", "skipped"}:
            raise ValueError("invalid stage status")
        manifest_path = self._run_dir(run_id) / "run_manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        else:
            manifest = {"run_id": run_id, "artifacts": [], "stages": {}}
        manifest["stages"][stage] = {"status": status, "error": error}
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
