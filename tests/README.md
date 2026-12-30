# Tests Directory

Beach Assistant testing spans legacy smoke scripts and the **Intelligence Upgrade 1.0 evaluation lab**.

Beach Assistant is a **research / decision-support prototype**. Passing synthetic evals does **not** prove real-world drowning detection or autonomous rescue capability.

## Structure

```
tests/
├── eval/                 # Evaluation lab (preferred for ML metrics)
│   ├── datasets/         # sample_synthetic (simulated) + future real_annotated
│   ├── detection/        # IoU, precision, recall, F1, AP/mAP
│   ├── tracking/         # Simplified continuity metrics (NOT MOTA/IDF1)
│   ├── risk/             # Alert FP / miss / timing
│   ├── runners/          # CLI → docs/eval/results/
│   ├── fiftyone/         # Optional visual inspection (not a production dep)
│   └── benchmarks/       # Isolated YOLOv8 vs YOLO26n compare interface
├── scripts/              # Legacy pipeline smoke scripts
│   ├── test_detection.py
│   └── quick_test.py
├── data/                 # Test videos
└── models/               # Reference weights (may be gitignored *.pt)
```

Docs: [`docs/eval/`](../docs/eval/) — methodology, baseline, environment, ByteTrack prep, Upgrade 1.0 report.

## Evaluation lab (synthetic smoke)

From repo root — no model download required:

```bash
PYTHONPATH=. python3 tests/eval/runners/run_detection_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json

PYTHONPATH=. python3 tests/eval/runners/run_tracking_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_tracking.json

PYTHONPATH=. python3 tests/eval/runners/run_risk_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_alerts.json
```

`source_type: simulated` fixtures only prove the runners and metrics code. Use `real_annotated` datasets before claiming beach accuracy.

## Legacy scripts

```bash
# Quick import / system checks (may expect ai/ on PYTHONPATH)
python tests/scripts/quick_test.py

# Detection against a video file (may download YOLO weights if missing — avoid in CI)
python tests/scripts/test_detection.py --source tests/data/<video>.mp4
```

**Caution:** `test_detection.py` can trigger Ultralytics weight downloads. Do not run that path when “no auto-download” constraints apply.

## Production baseline (unchanged)

| Component | Implementation |
|-----------|----------------|
| Detection | YOLOv8 / fine-tuned `best.pt` when present |
| Tracking | Norfair IoU via `PersonTracker` — **not** ByteTrack |
