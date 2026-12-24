"""TeX normalization and sandboxed external engine compilation."""

from __future__ import annotations

import base64
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
from typing import Any, Callable


EngineRunner = Callable[..., Any]
_ENGINE_NAMES = {"tectonic", "pdflatex", "xelatex", "lualatex"}
_UNSAFE_TEX = re.compile(
    r"\\(?:input|include|read|openin|openout|write|immediate|special|write18|ShellEscape|system|csname|endcsname)\b",
    re.IGNORECASE,
)
_GRAPHICS = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
_BIBLIOGRAPHY = re.compile(r"\\bibliography\{([^}]+)\}")
_GRAPHICS_COMMAND = re.compile(r"\\includegraphics\b")
_BIBLIOGRAPHY_COMMAND = re.compile(r"\\bibliography\b")


def _resolve_engine(engine: str | None, runner: EngineRunner | None) -> str | None:
    requested = engine or ("tectonic" if runner is not None else None)
    if requested is not None:
        if requested not in _ENGINE_NAMES:
            return None
        if runner is not None:
            return requested
        return shutil.which(requested)
    for candidate in ("tectonic", "pdflatex", "xelatex", "lualatex"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    return None


def _command(engine: str) -> list[str]:
    if "tectonic" in Path(engine).name.lower():
        return [engine, "main.tex"]
    return [engine, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "main.tex"]


def _validate_asset_references(source: str, assets: dict[str, Path] | None) -> bool:
    allowed = set((assets or {}).keys())
    graphics_commands = list(_GRAPHICS_COMMAND.finditer(source))
    graphics_references = list(_GRAPHICS.finditer(source))
    if len(graphics_commands) != len(graphics_references):
        return False
    for match in graphics_references:
        if match.group(1) not in allowed:
            return False
    bibliography_commands = list(_BIBLIOGRAPHY_COMMAND.finditer(source))
    bibliography_references = list(_BIBLIOGRAPHY.finditer(source))
    if len(bibliography_commands) != len(bibliography_references):
        return False
    for match in bibliography_references:
        name = match.group(1)
        if name not in allowed and f"{name}.bib" not in allowed:
            return False
    return True


def _kill_process_tree(process: subprocess.Popen) -> None:
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(process.pid)],
                capture_output=True,
                check=False,
            )
        except OSError:
            pass
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.kill()
    except OSError:
        pass


def _run_engine(command: list[str], work_dir: Path, timeout: float) -> subprocess.CompletedProcess:
    popen_kwargs: dict[str, Any] = {}
    if os.name == "nt":
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        popen_kwargs["start_new_session"] = True
    process = subprocess.Popen(
        command,
        cwd=work_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        **popen_kwargs,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_process_tree(process)
        process.communicate()
        raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def compile_tex_document(
    source: str,
    *,
    engine: str | None = None,
    max_retries: int = 3,
    timeout: float = 60.0,
    runner: EngineRunner | None = None,
    assets: dict[str, Path] | None = None,
    markdown: str | None = None,
) -> dict[str, Any]:
    """Normalize and compile TeX without writing outside a temporary directory.

    ``markdown`` is optional source metadata for alternative demo compilers.
    """

    from .tools import compile_tex

    base = {
        "status": "error",
        "tex": source,
        "normalization_errors": [],
        "retries": 0,
        "engine": None,
        "errors": [],
        "pdf_base64": None,
        "log": "",
    }
    if _UNSAFE_TEX.search(source):
        return {
            **base,
            "errors": [{
                "stage": "unsafe_tex",
                "message": "TeX contains disabled file access or shell commands",
            }],
        }

    if not _validate_asset_references(source, assets):
        return {
            **base,
            "errors": [{
                "stage": "unsafe_tex",
                "message": "graphics or bibliography path is not present in assets",
            }],
        }

    normalized = compile_tex(source, max_retries=max_retries)
    base.update({
        "tex": normalized["tex"],
        "normalization_errors": normalized["errors"],
        "retries": normalized["retries"],
    })
    if normalized["status"] == "failed":
        return {
            **base,
            "errors": [{"stage": "normalize", "message": "TeX normalization exceeded max_retries"}],
        }

    engine_path = _resolve_engine(engine, runner)
    if not engine_path:
        return {
            **base,
            "errors": [{
                "stage": "engine",
                "message": "unsupported or missing TeX engine; use tectonic, pdflatex, xelatex, or lualatex",
            }],
        }
    base["engine"] = engine_path

    try:
        with tempfile.TemporaryDirectory(prefix="omniresearch-tex-") as temporary:
            work_dir = Path(temporary).resolve()
            for relative, source_path in (assets or {}).items():
                destination = (work_dir / relative).resolve()
                if destination != work_dir and work_dir not in destination.parents:
                    return {
                        **base,
                        "errors": [{"stage": "assets", "message": "asset path escapes the build directory"}],
                    }
                source = Path(source_path)
                if not source.is_file():
                    return {
                        **base,
                        "errors": [{"stage": "assets", "message": f"asset not found: {relative}"}],
                    }
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
            (work_dir / "main.tex").write_text(normalized["tex"], encoding="utf-8")
            command = _command(engine_path)
            if runner is not None:
                completed = runner(command, cwd=work_dir, timeout=timeout)
            else:
                completed = _run_engine(command, work_dir, timeout)
            pdf_path = work_dir / "main.pdf"
            log = "\n".join(part for part in [completed.stdout or "", completed.stderr or ""] if part).strip()
            base["log"] = log
            if completed.returncode != 0 or not pdf_path.is_file():
                return {
                    **base,
                    "errors": [{
                        "stage": "compile",
                        "message": log or "TeX compilation failed without a PDF",
                    }],
                }
            try:
                pdf_data = pdf_path.read_bytes()
            except OSError as exc:
                return {
                    **base,
                    "errors": [{"stage": "compile", "message": str(exc)}],
                }
            return {
                **base,
                "status": "success",
                "pdf_base64": base64.b64encode(pdf_data).decode("ascii"),
            }
    except FileNotFoundError:
        return {
            **base,
            "errors": [{"stage": "engine", "message": f"engine not found: {engine_path}"}],
        }
    except subprocess.TimeoutExpired:
        return {
            **base,
            "errors": [{"stage": "timeout", "message": f"TeX compilation exceeded {timeout} seconds"}],
        }
    except OSError as exc:
        return {
            **base,
            "errors": [{"stage": "engine", "message": str(exc)}],
        }


def compile_tex_tool(
    source: str,
    *,
    output_path: str | Path | None = None,
    engine: str | None = None,
) -> dict[str, Any]:
    """Compile TeX with server-fixed bounds and a confined output root."""

    result = compile_tex_document(source, engine=engine)
    result["pdf_path"] = None
    if result["status"] != "success" or output_path is None:
        return result

    default_root = Path(tempfile.gettempdir()) / "omniresearch-exports"
    root = Path(os.getenv("OMNIRESEARCH_OUTPUT_DIR", str(default_root))).resolve()
    target = Path(output_path)
    if not target.is_absolute():
        target = root / target
    target = target.resolve()
    if target != root and root not in target.parents:
        return {
            **result,
            "status": "error",
            "errors": [{"stage": "output", "message": "output_path must stay within OMNIRESEARCH_OUTPUT_DIR"}],
            "pdf_base64": None,
        }
    try:
        root.mkdir(parents=True, exist_ok=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base64.b64decode(result["pdf_base64"]))
    except OSError as exc:
        return {
            **result,
            "status": "error",
            "errors": [{"stage": "output", "message": str(exc)}],
            "pdf_base64": None,
        }
    result["pdf_path"] = str(target)
    return result
