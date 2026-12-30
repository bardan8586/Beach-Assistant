# Beach Assistant — Evaluation Lab

Research metrics for detection, tracking, and risk/alert quality.

**Not** a certified drowning-rescue validation suite.

## Layout

```
tests/eval/
  schemas/          # JSON schemas for annotations + run manifests
  datasets/         # Ground truth (+ sample_synthetic fixture)
  detection/        # IoU, PR, F1, AP/mAP
  tracking/         # Simplified continuity / ID-switch metrics (not MOTA/IDF1)
  risk/             # Alert FP / miss / timing
  runners/          # CLI entrypoints → docs/eval/results/
  fiftyone/         # Optional visual inspection (Apache-2.0)
  benchmarks/       # Isolated YOLO baseline vs YOLO26n compare interface
```

Docs: `docs/eval/` (`evaluation-methodology.md`, `baseline.md`, `environment-setup.md`, `bytetrack-experiment-prep.md`).

## Quick smoke test

```bash
cd "$(git rev-parse --show-toplevel)"
PYTHONPATH=. python tests/eval/runners/run_detection_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json

PYTHONPATH=. python tests/eval/runners/run_tracking_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_tracking.json

PYTHONPATH=. python tests/eval/runners/run_risk_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_alerts.json
```

## Confusion matrices

Detection eval includes compact **person vs background** and **class** matrices (ASCII + JSON counts). Stdlib only — see `docs/eval/confusion-matrix.md`.

## Production baseline (unchanged)

- Detector: fine-tuned YOLOv8 `best.pt` when present
- Tracker: Norfair via `PersonTracker`
- Experiments (YOLO26n, ByteTrack) stay isolated until measured wins
