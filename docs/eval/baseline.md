# Production baseline (do not replace without evidence)

## Detection

| Field | Value |
|-------|--------|
| Stack | Ultralytics YOLO (`ai/detector.py`) |
| Preferred weights | `ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/weights/best.pt` when present |
| Fallback | `yolov8s.pt` (COCO-pretrained) via `ai/config.py` |
| Note | Fine-tuned weights are **beach/pool domain**; COCO fallback is not |

## Tracking

| Field | Value |
|-------|--------|
| Implementation | Norfair `Tracker` + custom IoU distance (`ai/tracker.py`) |
| Interface | `PersonTracker` |
| Config | `MAX_STALENESS`, `TRACKER_IOU_THRESHOLD` from `ai/config.py` (wired in `ai/main.py`) |
| Not used in production | ByteTrack / Roboflow `trackers` |

## How to establish numeric baselines

Until `real_annotated` data exists, only **simulated smoke** numbers are available:

```bash
PYTHONPATH=. python tests/eval/runners/run_detection_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json \
  --model-id yolov8n_finetuned_roboflow_v2 \
  --weights ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/weights/best.pt \
  --pretrained-note "beach/pool fine-tuned YOLOv8n (production baseline)"

PYTHONPATH=. python tests/eval/runners/run_tracking_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_tracking.json \
  --tracker-name norfair_iou

PYTHONPATH=. python tests/eval/runners/run_risk_eval.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_alerts.json
```

### Recorded runs

| Run | Source | Summary |
|-----|--------|---------|
| **P0 stock beach** (2026-12-06) | `real_annotated` (proposal-aided) | Pre-fix: R≈0.29–0.35 crowds. After recall-v2 config: F1≈0.83–0.90 — see [p0-real-beach-baseline.md](./p0-real-beach-baseline.md) + [recall-improvement-v2.md](./recall-improvement-v2.md) |
| Pilot `new.mp4` (2026-12-06) | `mixed_unknown` | Detection P=1.00 R=0.15 F1=0.26 — see [pilot-baseline-new-mp4.md](./pilot-baseline-new-mp4.md) |
| Synthetic smoke | `simulated` | Lab wiring only — not a performance baseline |

Paste further `docs/eval/results/*.md` links here as baselines are recorded.

## Experimental candidates (inactive)

| Candidate | Status | Licence |
|-----------|--------|---------|
| YOLO26n | Benchmark interface only; no auto-download; must not replace `best.pt` | AGPL-3.0 |
| ByteTrack (`trackers`) | Documented prep only; not implemented | Apache-2.0 (+ Supervision MIT) |

## Safety statement

Beach Assistant does **not** claim validated autonomous drowning detection. All metrics are for research reliability improvement.

## Status matrix

See [status-matrix.md](./status-matrix.md) for Implemented / Experimental / Planned distinctions.
