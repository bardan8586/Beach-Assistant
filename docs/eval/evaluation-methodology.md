# Evaluation methodology

Beach Assistant is a **research / decision-support prototype**. Metrics below support engineering comparison. They do **not** certify autonomous drowning rescue.

## Principles

1. Same dataset, same thresholds, same code path for any model comparison.
2. Record a full run manifest (model, tracker, versions, timestamps).
3. Label `source_type`: `simulated` vs `real_annotated`.
4. Never call simplified tracking scores “MOTA” or “IDF1”.
5. Never claim safety-critical accuracy without held-out real annotated footage.

## Detection

**Inputs:** ground-truth boxes + predicted boxes (class + confidence).

| Metric | Definition |
|--------|------------|
| IoU | Intersection-over-union of boxes |
| Match | Greedy by confidence; require IoU ≥ threshold (default 0.5) and class match |
| Precision | TP / (TP + FP) |
| Recall | TP / (TP + FN) |
| F1 | Harmonic mean of precision and recall |
| AP / mAP | 11-point interpolated AP per class; mean over classes when GT exists |

**Runner:** `tests/eval/runners/run_detection_eval.py`

## Tracking (simplified)

**Inputs:** GT track IDs + predicted track IDs with boxes per frame.

| Metric | Definition |
|--------|------------|
| Continuity ratio | Fraction of GT observations matched to some prediction |
| ID switches | Changes in predicted ID along one GT track (non-null consecutive) |
| Fragmentation events | Match → gap → match again on one GT track |
| Missed associations | GT boxes with no pred match |
| False track observations | Pred boxes with no GT match |

**Not MOTA / not IDF1.** Family name: `beach_assistant_simplified_tracking_v1`.

**Runner:** `tests/eval/runners/run_tracking_eval.py`

## Risk / alerts

**Inputs:** annotated risk events / risk labels vs predicted alerts with timestamps.

| Metric | Definition |
|--------|------------|
| Alert frequency | Count of predicted vs GT events |
| False-positive alerts | Predictions with no GT within time tolerance |
| Missed risk events | GT with no prediction within tolerance |
| Timing error | Mean \|t_pred − t_gt\| for matches (when timestamps reliable) |

**Runner:** `tests/eval/runners/run_risk_eval.py`

## Reproducibility

Every run writes JSON + Markdown under `docs/eval/results/` including:

- Model identifier and weights path / size
- Tracker name and config
- Dataset id + version + source_type
- Confidence and IoU thresholds
- Software versions (Python, ultralytics, torch, norfair, opencv, numpy)
- UTC timestamp and `run_id`

## Annotation workflow (recommended)

1. Label beach clips in **CVAT** (Community, MIT core) — free, local.
2. Export boxes / track IDs / optional risk tags to our JSON schema (`tests/eval/schemas/annotations.schema.json`).
3. Store under `tests/eval/datasets/real_annotated/`.
4. Optionally inspect with FiftyOne (`tests/eval/fiftyone/`).
