#!/usr/bin/env python3
"""
Run risk/alert evaluation against annotated risk events.

Usage (from repo root):
  PYTHONPATH=. python tests/eval/runners/run_risk_eval.py \\
    --annotations tests/eval/datasets/sample_synthetic/annotations.json \\
    --predictions tests/eval/datasets/sample_synthetic/predictions_alerts.json \\
    --out docs/eval/results
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.eval.risk.metrics import summarize_risk  # noqa: E402
from tests.eval.runners.common import (  # noqa: E402
    build_manifest,
    load_json,
    save_json,
    write_markdown_summary,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Beach Assistant risk/alert eval")
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "eval" / "results")
    parser.add_argument("--tolerance-ms", type=float, default=2000.0)
    parser.add_argument("--model-id", default="unknown")
    parser.add_argument("--weights", default="")
    parser.add_argument("--pretrained-note", default="unspecified")
    args = parser.parse_args()

    ann = load_json(args.annotations)
    pred_doc = load_json(args.predictions)

    gt_events = []
    for frame in ann.get("frames", []):
        t = float(frame.get("timestamp_ms", frame["frame_index"] * 100))
        for ev in frame.get("risk_events", []):
            gt_events.append((float(ev.get("timestamp_ms", t)), ev["label"], ev.get("track_id")))
        for obj in frame.get("objects", []):
            if obj.get("risk_label"):
                gt_events.append((t, obj["risk_label"], obj.get("track_id")))

    pred_events = []
    for ev in pred_doc.get("alerts", []):
        pred_events.append(
            (
                float(ev["timestamp_ms"]),
                ev["label"],
                ev.get("track_id"),
            )
        )

    summary = summarize_risk(
        pred_events,
        gt_events,
        time_tolerance_ms=args.tolerance_ms,
        source_type=ann.get("source_type", "unknown"),
    )

    manifest = build_manifest(
        dataset_id=ann.get("dataset_id", args.annotations.stem),
        dataset_version=ann.get("dataset_version", "v0"),
        source_type=ann.get("source_type", "unknown"),
        model={
            "identifier": args.model_id,
            "weights_path": args.weights,
            "pretrained_note": args.pretrained_note,
        },
        tracker={"name": "n/a_risk_eval"},
        thresholds={"time_tolerance_ms": args.tolerance_ms},
        results={"risk": summary},
        run_prefix="risk",
    )

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{manifest['run_id']}.json"
    md_path = out_dir / f"{manifest['run_id']}.md"
    save_json(json_path, manifest)
    write_markdown_summary(
        md_path,
        "Risk / alert evaluation summary",
        {
            "Run": {
                "run_id": manifest["run_id"],
                "source_type": manifest["source_type"],
            },
            "Metrics": {
                "tp": summary["tp"],
                "false_positive_alerts": summary["false_positive_alerts"],
                "missed_risk_events": summary["missed_risk_events"],
                "alert_frequency_predicted": summary["alert_frequency_predicted"],
                "mean_timing_error_ms": summary["mean_timing_error_ms"],
            },
            "Disclaimer": summary["disclaimer"],
        },
    )
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
