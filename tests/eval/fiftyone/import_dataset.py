#!/usr/bin/env python3
"""
Import Beach Assistant eval annotations + predictions into FiftyOne (optional).

Requires FiftyOne installed separately — see requirements-fiftyone.txt.
Does not run as part of the production pipeline.

Usage (from repo root, after installing FiftyOne):
  python tests/eval/fiftyone/import_dataset.py \\
    --annotations tests/eval/datasets/sample_synthetic/annotations.json \\
    --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json \\
    --name beach_sample_synthetic \\
    --launch
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _require_fiftyone():
    try:
        import fiftyone as fo  # noqa: F401
        return fo
    except ImportError:
        print(
            "FiftyOne is not installed.\n"
            "  pip install -r tests/eval/fiftyone/requirements-fiftyone.txt\n"
            "This is optional and not required to run Beach Assistant.",
            file=sys.stderr,
        )
        raise SystemExit(2)


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def build_dataset(fo, name: str, annotations: dict, predictions: dict, overwrite: bool):
    if name in fo.list_datasets():
        if overwrite:
            fo.delete_dataset(name)
        else:
            return fo.load_dataset(name)

    dataset = fo.Dataset(name)
    dataset.persistent = True

    pred_by_frame = {
        f["frame_index"]: f.get("objects", []) for f in predictions.get("frames", [])
    }

    for frame in annotations.get("frames", []):
        fi = frame["frame_index"]
        # Synthetic / annotation-only samples may have no image file.
        sample = fo.Sample(filepath=f"frame_{fi:06d}.jpg")
        sample["frame_index"] = fi
        sample["source_type"] = annotations.get("source_type", "unknown")
        sample["dataset_id"] = annotations.get("dataset_id", "unknown")

        gt_dets = []
        for obj in frame.get("objects", []):
            x1, y1, x2, y2 = obj["bbox"]
            # FiftyOne detections use relative [x, y, w, h]; without image size
            # we store absolute pixels in a custom field and a placeholder det.
            # Store absolute XYXY for FP/FN inspection without requiring image dims.
            # FiftyOne's bounding_box field expects relative XYWH when rendering
            # on images; keep raw boxes in parallel fields for annotation-only sets.
            gt_dets.append(
                fo.Detection(
                    label=obj["class_name"],
                    bounding_box=[0, 0, 0, 0],
                )
            )
        sample["ground_truth"] = fo.Detections(detections=gt_dets)
        sample["gt_boxes_xyxy"] = [obj["bbox"] for obj in frame.get("objects", [])]
        sample["gt_labels"] = [obj["class_name"] for obj in frame.get("objects", [])]

        pred_dets = []
        for obj in pred_by_frame.get(fi, []):
            pred_dets.append(
                fo.Detection(
                    label=obj["class_name"],
                    bounding_box=[0, 0, 0, 0],
                    confidence=float(obj.get("confidence", 1.0)),
                )
            )
        sample["predictions"] = fo.Detections(detections=pred_dets)
        sample["pred_boxes_xyxy"] = [
            obj["bbox"] for obj in pred_by_frame.get(fi, [])
        ]
        sample["pred_labels"] = [
            obj["class_name"] for obj in pred_by_frame.get(fi, [])
        ]
        sample["pred_scores"] = [
            float(obj.get("confidence", 1.0)) for obj in pred_by_frame.get(fi, [])
        ]
        dataset.add_sample(sample)

    dataset.save()
    return dataset


def main() -> int:
    fo = _require_fiftyone()
    parser = argparse.ArgumentParser(description="Import eval JSON into FiftyOne")
    parser.add_argument("--annotations", required=True, type=Path)
    parser.add_argument("--predictions", required=True, type=Path)
    parser.add_argument("--name", default="beach_assistant_eval")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--launch", action="store_true", help="Open FiftyOne App")
    args = parser.parse_args()

    ann = load_json(args.annotations)
    preds = load_json(args.predictions)
    dataset = build_dataset(fo, args.name, ann, preds, args.overwrite)
    print(f"Dataset '{dataset.name}' has {len(dataset)} samples")
    print("Inspect false positives/negatives by comparing ground_truth vs predictions.")
    if args.launch:
        session = fo.launch_app(dataset)
        print("FiftyOne App launched. Press Ctrl+C to exit.")
        session.wait()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
