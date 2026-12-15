from __future__ import annotations

import os
from pathlib import Path

from . import ROOT


def user_home() -> Path:
    value = os.environ.get("TY_VOICE_MAC_HOME")
    return Path(value).expanduser() if value else Path.home() / "Library" / "Application Support" / "TY-Voice-Mac"


def model_home() -> Path:
    value = os.environ.get("TY_VOICE_MAC_MODEL_HOME")
    if value:
        return Path(value).expanduser()
    if (ROOT / "runtime").exists() or (ROOT / "models").is_dir():
        return ROOT / "models"
    value = os.environ.get("HF_HUB_CACHE")
    if value:
        return Path(value).expanduser()
    value = os.environ.get("HF_HOME")
    if value:
        return Path(value).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def ensure_user_home() -> Path:
    root = user_home()
    (root / "voices").mkdir(parents=True, exist_ok=True)
    return root


def resolve_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (Path.cwd() / path).resolve()
