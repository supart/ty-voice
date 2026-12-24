#!/usr/bin/env python3
"""Build a self-contained Apple Silicon ASR offline package.

The builder never downloads a model. It copies the local Python runtime, the
current virtual environment's site-packages, and a complete local Qwen3-ASR
snapshot into a temporary staging directory before creating the zip.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
PACKAGE_NAME = f"ASR-{VERSION}-macOS-AppleSilicon-Offline"
MODEL_ID = "Qwen/Qwen3-ASR-0.6B-hf"
MODEL_DIR = "Qwen3-ASR-0.6B-hf"


def hash_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def find_python_root() -> tuple[Path, Path]:
    configured = os.environ.get("TY_ASR_BUILD_PYTHON")
    python = Path(configured).expanduser() if configured else ROOT.parent / ".venv" / "bin" / "python"
    if not python.exists():
        python = Path(sys.executable)
    resolved = python.resolve()
    runtime_root = resolved.parents[1]
    site_packages = ROOT.parent / ".venv" / "lib" / "python3.12" / "site-packages"
    if not site_packages.is_dir():
        site_packages = Path(
            subprocess.check_output(
                [str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                text=True,
            ).strip()
        )
    return runtime_root, site_packages


def find_model_snapshot() -> Path:
    configured = os.environ.get("TY_ASR_MODEL")
    if configured:
        candidate = Path(configured).expanduser().resolve()
        if candidate.is_file():
            candidate = candidate.parent
        if (candidate / "config.json").is_file() and (candidate / "model.safetensors").is_file():
            return candidate
        raise SystemExit(f"TY_ASR_MODEL 不是完整模型目录: {candidate}")

    cache = Path.home() / ".cache" / "huggingface" / "hub"
    snapshots = cache / "models--Qwen--Qwen3-ASR-0.6B-hf" / "snapshots"
    candidates = sorted(
        (
            item
            for item in snapshots.iterdir()
            if item.is_dir()
            and (item / "config.json").is_file()
            and (item / "model.safetensors").is_file()
        ),
        key=lambda item: item.stat().st_mtime,
        reverse=True,
    ) if snapshots.is_dir() else []
    if not candidates:
        raise SystemExit(
            "没有找到本地 Qwen3-ASR-0.6B 快照；请先在联网机器准备模型，"
            "或设置 TY_ASR_MODEL。构建脚本不会联网下载。"
        )
    return candidates[0]


def copy_tree(source: Path, destination: Path) -> None:
    shutil.copytree(source, destination, symlinks=False, dirs_exist_ok=True)


def remove_cache_files(root: Path) -> None:
    for path in root.rglob("__pycache__"):
        if path.is_dir():
            shutil.rmtree(path)
    for path in root.rglob("*.pyc"):
        path.unlink(missing_ok=True)
    for path in root.rglob("*.pyo"):
        path.unlink(missing_ok=True)
    for path in root.rglob(".DS_Store"):
        path.unlink(missing_ok=True)


def package_size(root: Path) -> int:
    return sum(path.stat().st_size for path in root.rglob("*") if path.is_file())


def write_manifest(stage: Path, model: Path) -> None:
    model_file = stage / "models" / MODEL_DIR / "model.safetensors"
    manifest = {
        "package": PACKAGE_NAME,
        "version": VERSION,
        "platform": "macOS Apple Silicon",
        "offline": True,
        "model_id": MODEL_ID,
        "model_sha256": hash_file(model_file),
        "model_bytes": model_file.stat().st_size,
        "runtime": "embedded CPython 3.12 for macOS Apple Silicon",
        "dependencies": "embedded site-packages",
        "payload_bytes": package_size(stage),
    }
    (stage / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def zip_stage(stage: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        output,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=6,
    ) as archive:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(stage.parent))


def main() -> int:
    runtime, site_packages = find_python_root()
    model = find_model_snapshot()
    if not (runtime / "bin" / "python3.12").is_file():
        raise SystemExit(f"找不到可嵌入的 Python 运行时: {runtime}")

    output_dir = ROOT / "dist"
    zip_path = output_dir / f"{PACKAGE_NAME}.zip"
    sha_path = output_dir / f"{PACKAGE_NAME}.sha256"
    if zip_path.exists():
        zip_path.unlink()
    if sha_path.exists():
        sha_path.unlink()

    with tempfile.TemporaryDirectory(prefix="ty-asr-build-") as temp:
        stage_root = Path(temp) / PACKAGE_NAME
        stage_root.mkdir(parents=True)
        copy_tree(runtime, stage_root / "runtime")
        copy_tree(site_packages, stage_root / "runtime" / "lib" / "python3.12" / "site-packages")
        copy_tree(model, stage_root / "models" / MODEL_DIR)
        copy_tree(ROOT / "asr", stage_root / "asr")
        shutil.copy2(ROOT / "asr-mac", stage_root / "asr-mac")
        shutil.copy2(ROOT / "README.md", stage_root / "README.md")
        shutil.copy2(ROOT / "VERSION", stage_root / "VERSION")
        project_license = ROOT.parent / "LICENSE"
        if project_license.is_file():
            shutil.copy2(project_license, stage_root / "LICENSE")
        remove_cache_files(stage_root)
        write_manifest(stage_root, model)
        stage_root.joinpath("asr-mac").chmod(
            stage_root.joinpath("asr-mac").stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        )
        zip_stage(stage_root, zip_path)

    sha_path.write_text(f"{hash_file(zip_path)}  {zip_path.name}\n", encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "package": str(zip_path),
        "sha256": str(sha_path),
        "bytes": zip_path.stat().st_size,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
