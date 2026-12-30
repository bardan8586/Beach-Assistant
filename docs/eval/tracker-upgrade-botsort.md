# Tracker A/B: Norfair vs ByteTrack / OC-SORT / BoT-SORT (P0 real-beach)

**Date:** 2026-12-19  
**Decision:** **Not promoted.** Norfair stays the production default. The `trackers` backends remain available behind `TRACKER_BACKEND` for further experiments only.

Reproduce:
```bash
PYTHONPATH=. .venv-track/bin/python tests/eval/benchmarks/compare_trackers.py
```

## Method

- Detector: `best.pt` (YOLOv8n fine-tuned), single-scale, `conf=0.22`, run on **every frame** up to the last annotated keyframe.
- Trackers: `trackers==2.7.1` (Apache-2.0), scored on the annotated keyframes with `tests/eval/tracking/metrics.py` (`iou_threshold=0.5`).
- Baseline: production Norfair output from `predictions_tracking_v2.json` (v2 config, **includes the multi-scale far pass**).

**Not apples-to-apples:** the baseline used multi-scale detections; the `trackers` runs used single-scale. The `trackers` backends therefore saw fewer far/small swimmers, which explains most of their lower matched counts.

## Results

| Clip | Tracker | Continuity | ID switches | Frag. | Missed assoc. | Matched |
|---|---|---:|---:|---:|---:|---:|
| children_ocean_swim | Norfair (v2) | 0.78 | 2 | 0 | 4 | 14 |
| children_ocean_swim | ByteTrack | 0.56 | 1 | 0 | 8 | 10 |
| children_ocean_swim | OC-SORT | 0.50 | 0 | 0 | 9 | 9 |
| children_ocean_swim | BoT-SORT | 0.61 | 0 | 0 | 7 | 11 |
| crowd_sunny_waves | Norfair (v2) | 0.70 | 20 | 1 | 39 | 91 |
| crowd_sunny_waves | ByteTrack | 0.45 | 10 | 0 | 71 | 59 |
| crowd_sunny_waves | OC-SORT | 0.25 | 2 | 0 | 98 | 32 |
| crowd_sunny_waves | BoT-SORT | 0.34 | 6 | 0 | 86 | 44 |
| crowd_tourists_swim | Norfair (v2) | 0.83 | 59 | 4 | 24 | 118 |
| crowd_tourists_swim | ByteTrack | 0.49 | 17 | 5 | 73 | 69 |
| crowd_tourists_swim | OC-SORT | 0.31 | 12 | 3 | 98 | 44 |
| crowd_tourists_swim | BoT-SORT | 0.43 | 17 | 4 | 81 | 61 |

Fewer ID switches for the `trackers` backends mostly reflect **fewer tracked people**, not better association. No backend beats Norfair on continuity or matched pairs.

## Earlier invalid run (discarded)

An earlier version fed trackers only the sparse annotated keyframes (8 frames per clip, 60–120 frames apart). That leaves tracks unconfirmed and produced misleading numbers (e.g. "59 → 16 ID switches"). Those results were removed.

## Next step for a fair test

Feed the `trackers` backends the same multi-scale detections the production pipeline uses (run `ai/main.py` detection with `TRACKER_BACKEND=botsort` in a Python 3.10+ env), then compare.
