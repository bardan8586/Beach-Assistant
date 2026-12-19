#!/usr/bin/env python3
"""
Experimental detector benchmark interface.

Compares prediction JSON files produced offline for:
  - Production baseline: fine-tuned YOLOv8 (e.g. best.pt)
  - Experimental candidate: YOLO26n (manual weights only — no auto-download)

This script NEVER:
  - replaces best.pt
  - downloads model weights
  - declares a winner without comparable metrics

Usage (from repo root):
  PYTHONPATH=. python tests/eval/benchmarks/compare_detectors.py \\
    --annotations tests/eval/datasets/sample_synthetic/annotations.json \\
    --baseline-preds tests/eval/datasets/sample_synthetic/predictions_detection.json \\
    --baseline-id yolov8n_finetuned_roboflow_v2 \\
    --baseline-weights ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/weights/best.pt \\
    --baseline-note "beach/pool fine-tuned YOLOv8n (production baseline)" \\
    --candidate-preds tests/eval/datasets/sample_synthetic/predictions_detection.json \\
    --candidate-id yolo26n_experimental \\
    --candidate-weights "" \\
    --candidate-note "YOLO26n COCO-pretrained experimental — provide local weights path when available" \\
    --out docs/eval/results
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.eval.detection.metrics import (  # noqa: E402
    match_detections,
    mean_average_precision,
    summarize_detection_run,
)
from tests.eval.runners.common import (  # noqa: E402
    build_manifest,
    load_json,
    save_json,
    weights_bytes,
    write_markdown_summary,
)


def eval_predictions(
    ann: Dict[str, Any],
    pred_doc: Dict[str, Any],
    iou: float,
    conf: float,
) -> Dict[str, Any]:
    frame_results = []
    pairs = []
    t0 = time.perf_counter()
    for frame in ann.get("frames", []):
        fi = frame["frame_index"]
        gts = [(obj["bbox"], obj["class_name"]) for obj in frame.get("objects", [])]
        pred_frame = next(
            (p for p in pred_doc.get("frames", []) if p.get("frame_index") == fi),
            {"objects": []},
        )
        preds = []
        for obj in pred_frame.get("objects", []):
            c = float(obj.get("confidence", 1.0))
            if c < conf:
                continue
            preds.append((obj["bbox"], c, obj["class_name"]))
        frame_results.append(match_detections(preds, gts, iou_threshold=iou))
        pairs.append((preds, gts))
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    summary = summarize_detection_run(frame_results, iou_threshold=iou)
    map_stats = mean_average_precision(pairs, iou_threshold=iou)
    # Prefer recorded inference time from prediction file if present
    recorded = pred_doc.get("inference_ms_total") or pred_doc.get("inference_ms_mean")
    return {
        "detection": summary,
        "mAP": map_stats,
        "eval_wall_ms": elapsed_ms,
        "inference_ms_reported": recorded,
    }


def side_block(
    *,
    model_id: str,
    weights: str,
    note: str,
    metrics: Dict[str, Any],
) -> Dict[str, Any]:
    return {
        "identifier": model_id,
        "weights_path": weights or None,
        "pretrained_note": note,
        "weights_bytes": weights_bytes(weights) if weights else None,
        "metrics": metrics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare baseline vs experimental detector")
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--baseline-preds", required=True, type=Path)
    parser.add_argument("--candidate-preds", required=True, type=Path)
    parser.add_argument("--baseline-id", required=True)
    parser.add_argument("--candidate-id", required=True)
    parser.add_argument("--baseline-weights", default="")
    parser.add_argument("--candidate-weights", default="")
    parser.add_argument("--baseline-note", default="fine-tuned production baseline")
    parser.add_argument(
        "--candidate-note",
        default="experimental — document COCO-pretrained vs fine-tuned",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "eval" / "results")
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--conf", type=float, default=0.35)
    args = parser.parse_args()

    if args.candidate_weights:
        cand_path = Path(args.candidate_weights)
        if not cand_path.is_file():
            print(
                f"ERROR: candidate weights not found at {cand_path}. "
                "Do not auto-download. Place weights locally or omit --candidate-weights.",
                file=sys.stderr,
            )
            return 1

    ann = load_json(args.annotations)
    baseline_m = eval_predictions(ann, load_json(args.baseline_preds), args.iou, args.conf)
    candidate_m = eval_predictions(ann, load_json(args.candidate_preds), args.iou, args.conf)

    baseline = side_block(
        model_id=args.baseline_id,
        weights=args.baseline_weights,
        note=args.baseline_note,
        metrics=baseline_m,
    )
    candidate = side_block(
        model_id=args.candidate_id,
        weights=args.candidate_weights,
        note=args.candidate_note,
        metrics=candidate_m,
    )

    results = {
        "baseline": baseline,
        "candidate": candidate,
        "comparison_rules": (
            "YOLO26 must not be declared superior unless metrics are comparable "
            "on the same dataset, thresholds, and methodology. "
            "COCO-pretrained vs beach/pool-fine-tuned must be stated explicitly."
        ),
        "production_baseline_unchanged": True,
    }

    manifest = build_manifest(
        dataset_id=ann.get("dataset_id", "unknown"),
        dataset_version=ann.get("dataset_version", "v0"),
        source_type=ann.get("source_type", "unknown"),
        model={
            "identifier": f"{args.baseline_id}_vs_{args.candidate_id}",
            "weights_path": "see results.baseline / results.candidate",
            "pretrained_note": "side-by-side experimental benchmark",
        },
        tracker={"name": "n/a_detection_benchmark"},
        thresholds={"confidence": args.conf, "iou_match": args.iou},
        results=results,
        run_prefix="bench",
    )

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{manifest['run_id']}.json"
    md_path = out_dir / f"{manifest['run_id']}.md"
    save_json(json_path, manifest)

    b_det = baseline_m["detection"]
    c_det = candidate_m["detection"]
    write_markdown_summary(
        md_path,
        "Detector benchmark (experimental)",
        {
            "Rules": results["comparison_rules"],
            "Baseline": {
                "id": args.baseline_id,
                "note": args.baseline_note,
                "weights": args.baseline_weights or "(preds only)",
                "precision": round(b_det["precision"], 4),
                "recall": round(b_det["recall"], 4),
                "f1": round(b_det["f1"], 4),
                "mAP": round(baseline_m["mAP"]["mAP"], 4),
                "weights_bytes": baseline["weights_bytes"],
                "inference_ms_reported": baseline_m["inference_ms_reported"],
            },
            "Candidate": {
                "id": args.candidate_id,
                "note": args.candidate_note,
                "weights": args.candidate_weights or "(preds only / not downloaded)",
                "precision": round(c_det["precision"], 4),
                "recall": round(c_det["recall"], 4),
                "f1": round(c_det["f1"], 4),
                "mAP": round(candidate_m["mAP"]["mAP"], 4),
                "weights_bytes": candidate["weights_bytes"],
                "inference_ms_reported": candidate_m["inference_ms_reported"],
            },
            "Verdict": (
                "No automatic winner. Inspect numbers and source_type before any "
                "production change. best.pt remains the baseline."
            ),
        },
    )
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
