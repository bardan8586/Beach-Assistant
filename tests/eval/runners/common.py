"""Shared helpers for evaluation runners (manifest, software versions, IO)."""

from __future__ import annotations

import json
import platform
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id(prefix: str = "eval") -> str:
    return f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{uuid.uuid4().hex[:8]}"


def software_versions() -> Dict[str, str]:
    versions = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
    }
    for name, mod in (
        ("ultralytics", "ultralytics"),
        ("torch", "torch"),
        ("norfair", "norfair"),
        ("opencv", "cv2"),
        ("numpy", "numpy"),
    ):
        try:
            m = __import__(mod)
            versions[name] = getattr(m, "__version__", "unknown")
        except Exception:
            versions[name] = "not_installed"
    return versions


def weights_bytes(path: Optional[str]) -> Optional[int]:
    if not path:
        return None
    p = Path(path)
    if p.is_file():
        return p.stat().st_size
    return None


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=False)
        f.write("\n")


def write_markdown_summary(path: Path, title: str, sections: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {title}", "", f"_Generated: {utc_now_iso()}_", ""]
    for heading, body in sections.items():
        lines.append(f"## {heading}")
        lines.append("")
        if isinstance(body, dict):
            for k, v in body.items():
                lines.append(f"- **{k}**: `{v}`")
        else:
            lines.append(str(body))
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def build_manifest(
    *,
    dataset_id: str,
    dataset_version: str,
    source_type: str,
    model: Dict[str, Any],
    tracker: Dict[str, Any],
    thresholds: Dict[str, Any],
    results: Dict[str, Any],
    run_prefix: str = "eval",
) -> Dict[str, Any]:
    return {
        "run_id": new_run_id(run_prefix),
        "timestamp_utc": utc_now_iso(),
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "source_type": source_type,
        "model": model,
        "tracker": tracker,
        "thresholds": thresholds,
        "software": software_versions(),
        "results": results,
        "disclaimer": (
            "Beach Assistant research evaluation. Not a certified "
            "autonomous drowning-rescue validation."
        ),
    }
