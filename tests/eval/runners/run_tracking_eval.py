#!/usr/bin/env python3
"""
Run simplified tracking evaluation (NOT official MOTA/IDF1).

Usage (from repo root):
  PYTHONPATH=. python tests/eval/runners/run_tracking_eval.py \\
    --annotations tests/eval/datasets/sample_synthetic/annotations.json \\
    --predictions tests/eval/datasets/sample_synthetic/predictions_tracking.json \\
    --out docs/eval/results
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.eval.runners.common import (  # noqa: E402
    build_manifest,
    load_json,
    save_json,
    write_markdown_summary,
)
from tests.eval.tracking.metrics import summarize_tracking  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Beach Assistant tracking eval")
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "eval" / "results")
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--tracker-name", default="norfair_iou")
    parser.add_argument("--max-staleness", type=float, default=1.0)
    parser.add_argument("--tracker-iou", type=float, default=0.2)
    parser.add_argument("--model-id", default="unknown")
    parser.add_argument("--weights", default="")
    parser.add_argument("--pretrained-note", default="unspecified")
    args = parser.parse_args()

    ann = load_json(args.annotations)
    pred_doc = load_json(args.predictions)

    gt_obs = []
    for frame in ann.get("frames", []):
        fi = frame["frame_index"]
        for obj in frame.get("objects", []):
            tid = obj.get("track_id")
            if tid is None:
                continue
            gt_obs.append((fi, int(tid), obj["bbox"]))

    pred_obs = []
    for frame in pred_doc.get("frames", []):
        fi = frame["frame_index"]
        for obj in frame.get("objects", []):
            tid = obj.get("track_id")
            if tid is None:
                continue
            pred_obs.append((fi, int(tid), obj["bbox"]))

    summary = summarize_tracking(pred_obs, gt_obs, iou_threshold=args.iou)

    manifest = build_manifest(
        dataset_id=ann.get("dataset_id", args.annotations.stem),
        dataset_version=ann.get("dataset_version", "v0"),
        source_type=ann.get("source_type", "unknown"),
        model={
            "identifier": args.model_id,
            "weights_path": args.weights,
            "pretrained_note": args.pretrained_note,
        },
        tracker={
            "name": args.tracker_name,
            "max_staleness": args.max_staleness,
            "iou_threshold": args.tracker_iou,
        },
        thresholds={"iou_match": args.iou},
        results={"tracking": summary},
        run_prefix="trk",
    )

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{manifest['run_id']}.json"
    md_path = out_dir / f"{manifest['run_id']}.md"
    save_json(json_path, manifest)
    write_markdown_summary(
        md_path,
        "Tracking evaluation summary (simplified)",
        {
            "Run": {
                "run_id": manifest["run_id"],
                "tracker": args.tracker_name,
                "source_type": manifest["source_type"],
            },
            "Metrics": {
                "id_switches": summary["id_switches"],
                "track_fragmentation_events": summary["track_fragmentation_events"],
                "continuity_ratio": round(summary["continuity_ratio"], 4),
                "missed_associations": summary["missed_associations"],
                "false_track_observations": summary["false_track_observations"],
            },
            "Disclaimer": summary["disclaimer"],
        },
    )
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
