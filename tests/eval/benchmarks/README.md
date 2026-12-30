# Experimental detector benchmarks

Isolated from the production inference pipeline (`ai/main.py`).

## Baseline (production)

- Fine-tuned YOLOv8 weights when present:  
  `ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/weights/best.pt`
- Tracker: Norfair IoU (`PersonTracker`) — not part of this detector-only compare

## Candidate (experimental)

- YOLO26n — **manual weights only**
- Ultralytics AGPL-3.0 licence applies
- Do **not** auto-download `yolo26n.pt` in CI or scripts
- Document whether weights are COCO-pretrained or fine-tuned

## Workflow

1. Run each model offline yourself; export predictions JSON (same schema as `datasets/sample_synthetic/predictions_detection.json`). Optionally include `inference_ms_mean`.
2. Score both with `compare_detectors.py` on the **same** annotations.
3. Record results under `docs/eval/results/`.
4. Only consider replacing the baseline after repeated gains on `real_annotated` data.

```bash
PYTHONPATH=. python tests/eval/benchmarks/compare_detectors.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --baseline-preds tests/eval/datasets/sample_synthetic/predictions_detection.json \
  --baseline-id yolov8n_finetuned \
  --baseline-weights ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/weights/best.pt \
  --baseline-note "beach/pool fine-tuned YOLOv8n" \
  --candidate-preds tests/eval/datasets/sample_synthetic/predictions_detection.json \
  --candidate-id yolo26n_experimental \
  --candidate-note "placeholder preds — replace with YOLO26n local run"
```
