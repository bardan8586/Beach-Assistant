#!/usr/bin/env python3
"""
Run detection evaluation against a labelled JSON dataset.

Usage (from repo root):
  PYTHONPATH=. python tests/eval/runners/run_detection_eval.py \\
    --annotations tests/eval/datasets/sample_synthetic/annotations.json \\
    --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json \\
    --out docs/eval/results

Does not load YOLO weights. Pass precomputed predictions JSON so the lab
stays lightweight and never auto-downloads models.

Includes compact confusion matrices (stdlib only — no sklearn/plots).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.eval.detection.confusion import (  # noqa: E402
    class_confusion_from_matches,
    detection_outcome_confusion,
    format_ascii_matrix,
    per_class_prf,
)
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Beach Assistant detection eval")
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "eval" / "results")
    parser.add_argument("--iou", type=float, default=0.5)
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--model-id", default="unknown")
    parser.add_argument("--weights", default="")
    parser.add_argument(
        "--pretrained-note",
        default="unspecified — document COCO-pretrained vs fine-tuned",
    )
    parser.add_argument(
        "--class-sensitive",
        action="store_true",
        help="Require class name match for TP (default: localization-only match)",
    )
    args = parser.parse_args()

    ann = load_json(args.annotations)
    pred_doc = load_json(args.predictions)

    frame_results = []
    pairs = []
    for frame in ann.get("frames", []):
        fi = frame["frame_index"]
        gts = [(obj["bbox"], obj["class_name"]) for obj in frame.get("objects", [])]
        pred_frame = next(
            (p for p in pred_doc.get("frames", []) if p.get("frame_index") == fi),
            {"objects": []},
        )
        preds = []
        for obj in pred_frame.get("objects", []):
            conf = float(obj.get("confidence", 1.0))
            if conf < args.conf:
                continue
            # Prefer original fine-tuned class if present (for confusion), else class_name
            cls = obj.get("class_name_original") or obj.get("class_name") or "person"
            preds.append((obj["bbox"], conf, str(cls)))
        matched = match_detections(
            preds,
            gts,
            iou_threshold=args.iou,
            class_sensitive=args.class_sensitive,
        )
        frame_results.append(matched)
        pairs.append((preds, gts))

    summary = summarize_detection_run(frame_results, iou_threshold=args.iou)
    map_stats = mean_average_precision(pairs, iou_threshold=args.iou)

    outcome_cm = detection_outcome_confusion(
        pairs, iou_threshold=args.iou, class_sensitive=False
    )
    class_cm = class_confusion_from_matches(pairs, iou_threshold=args.iou)
    class_prf = per_class_prf(class_cm)

    results = {
        "detection": summary,
        "mAP": map_stats,
        "confusion_outcome": outcome_cm,
        "confusion_class": class_cm,
        "per_class_prf": class_prf,
    }

    manifest = build_manifest(
        dataset_id=ann.get("dataset_id", args.annotations.stem),
        dataset_version=ann.get("dataset_version", "v0"),
        source_type=ann.get("source_type", "unknown"),
        model={
            "identifier": args.model_id,
            "weights_path": args.weights,
            "pretrained_note": args.pretrained_note,
            "weights_bytes": weights_bytes(args.weights) if args.weights else None,
        },
        tracker={"name": "n/a_detection_only"},
        thresholds={"confidence": args.conf, "iou_match": args.iou},
        results=results,
        run_prefix="det",
    )

    out_dir = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{manifest['run_id']}.json"
    md_path = out_dir / f"{manifest['run_id']}.md"
    save_json(json_path, manifest)

    outcome_ascii = format_ascii_matrix(outcome_cm)
    class_ascii = format_ascii_matrix(class_cm)

    write_markdown_summary(
        md_path,
        "Detection evaluation summary",
        {
            "Run": {
                "run_id": manifest["run_id"],
                "dataset_id": manifest["dataset_id"],
                "source_type": manifest["source_type"],
                "model": args.model_id,
                "weights": args.weights or "(none)",
                "pretrained_note": args.pretrained_note,
            },
            "Metrics": {
                "precision": round(summary["precision"], 4),
                "recall": round(summary["recall"], 4),
                "f1": round(summary["f1"], 4),
                "mAP": round(map_stats["mAP"], 4),
                "tp": summary["tp"],
                "fp": summary["fp"],
                "fn": summary["fn"],
            },
            "Confusion (person vs background)": f"```\n{outcome_ascii}\n```",
            "Confusion (classes after IoU match)": f"```\n{class_ascii}\n```",
            "Caution": (
                "Research prototype metrics only. "
                f"Source type: {manifest['source_type']}. "
                "Confusion matrices are compact count tables (no plot files)."
            ),
        },
    )
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")
    print(
        f"precision={summary['precision']:.3f} recall={summary['recall']:.3f} "
        f"f1={summary['f1']:.3f} mAP={map_stats['mAP']:.3f}"
    )
    print("\n-- outcome confusion --")
    print(outcome_ascii)
    print("\n-- class confusion --")
    print(class_ascii)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
