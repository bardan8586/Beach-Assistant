# Pilot baseline — `tests/data/new.mp4`

**Date:** 2026-12-06  
**Purpose:** Practice annotation → prediction → eval loop.  
**`source_type`:** `mixed_unknown` — **not** real beach proof. Do not cite as ocean-rescue accuracy.

## Setup

| Item | Value |
|------|--------|
| Clip | `tests/data/new.mp4` (10s, 1280×720, 24 fps) |
| GT | `tests/eval/datasets/pilot_new_mp4/annotations.json` — curated pilot (proposal-aided), 6 keyframes |
| Detector | Fine-tuned YOLOv8n `best.pt`, conf **0.35** |
| Tracker | Norfair IoU (`MAX_STALENESS=1.0`, `TRACKER_IOU_THRESHOLD=0.2`) |
| Predictions | Same keyframes after full-video track update |

## Detection (class remapped to `person` for localization)

| Metric | Value |
|--------|------:|
| Precision | **1.000** |
| Recall | **0.150** |
| F1 | 0.261 |
| mAP@0.5 | 0.182 |
| TP / FP / FN | see `docs/eval/results/det_20261206T051733Z_f456d64d.json` |

**Reading:** At the production confidence threshold, boxes that fire are usually on a person (high precision), but **most annotated people are missed** (low recall). That matches the visual review: ~1–2 dets/frame vs ~5–9 GT people/frame.

## Tracking (simplified — not MOTA/IDF1)

From `docs/eval/results/trk_20261206T051733Z_c3921971.md` (keyframe subsample):

| Metric | Value |
|--------|------:|
| Continuity ratio | **0.225** |
| ID switches | 2 |
| Fragmentation events | 1 |
| Missed associations | 31 |
| False track observations | 1 |

**Reading:** Continuity is poor mainly because **detections are sparse** (missed associations dominate). The earlier **58 IDs / 10s** E2E count is still a fragmentation *hypothesis* for the full video; on these 6 GT keyframes, ID switches are low (2) while misses are high (31). So the first problem to trust is **recall**, not a tracker swap.

## What this does / does not prove

| Proves | Does not prove |
|--------|----------------|
| Eval lab works on a non-synthetic clip | Real-world beach accuracy |
| Baseline tends to **miss** many swimmers at conf 0.35 | That ByteTrack would fix recall |
| High precision / low recall tradeoff is the first place to look | Safety-alert quality (no risk events labelled) |

## Next

1. Improve GT with CVAT if this clip stays in the set (or replace with real beach clips).  
2. Optional: threshold sweep (0.15–0.50) on the **same** GT — still pilot only.  
3. **Do not** swap YOLO26/ByteTrack until a `real_annotated` set exists.
