# P0 real-beach stock baseline (2026-12-06)

**Goal:** Measure production **YOLOv8n fine-tuned `best.pt` + Norfair** on curated free-stock beach clips — not random empty scenery.

**Caveats**

- Labels are **proposal-aided** (low-conf detector NMS + temporal ID link), not CVAT-grade human boxes. Tiny people the proposal stage also misses are under-counted in GT → reported recall is an **upper bound** vs exhaustive human labels.
- Footage is free Pexels/Mixkit stock (`tests/data/real_beach/LICENSES.md`), not lifeguard-tower cameras.
- No safety/distress events labelled.
- Beach Assistant remains a research / decision-support prototype.

## Clips

| Clip | Path | Role |
|------|------|------|
| crowd_sunny_waves | crowded shore + waterline | Crowd / overlaps |
| crowd_tourists_swim | busy tourists in water | Crowd + swimming |
| children_ocean_swim | shore group + waves | Shore transition |

Datasets: `tests/eval/datasets/real_beach/<clip>/`

## Detection @ conf 0.35 (class → `person`)

| Clip | Precision | Recall | F1 | mAP@0.5 | TP | FP | FN |
|------|----------:|-------:|---:|--------:|---:|---:|---:|
| crowd_sunny_waves | 0.949 | **0.285** | 0.438 | 0.268 | 37 | 2 | 93 |
| crowd_tourists_swim | 0.980 | **0.345** | 0.510 | 0.360 | 49 | 1 | 93 |
| children_ocean_swim | 1.000 | **0.556** | 0.714 | 0.545 | 10 | 0 | 8 |

**Pattern:** high precision, **weak recall** — same story as the `new.mp4` pilot. Crowded scenes are worst.

## Tracking (simplified — not MOTA/IDF1)

| Clip | Continuity | ID switches | Missed assoc. | Fragmentation |
|------|----------:|------------:|--------------:|--------------:|
| crowd_sunny_waves | 0.35 | 6 | 84 | 0 |
| crowd_tourists_swim | 0.44 | **27** | 80 | 4 |
| children_ocean_swim | 0.61 | 2 | 7 | 0 |

**Reading:** Missed associations dominate. Crowded tourist clip also shows many ID switches once people are detected — fragmentation is real there, but **fixing recall first** still matters more than swapping ByteTrack blindly.

## Result artefacts

- `docs/eval/results/det_20261206T053819Z_*.json`
- `docs/eval/results/trk_20261206T053819Z_*.json` / `…d5a27cdb.json`

## What not to do next

- Do **not** declare YOLO26/ByteTrack winners yet.
- Do **not** claim autonomous rescue performance from these numbers.

## Follow-up: recall improvement v2 (applied)

Production defaults updated; same GT re-scored. See [recall-improvement-v2.md](./recall-improvement-v2.md).

| Clip | F1 before → after |
|------|-------------------|
| crowd_sunny_waves | 0.44 → **0.83** |
| crowd_tourists_swim | 0.51 → **0.86** |
| children_ocean_swim | 0.71 → **0.90** |

## Sensible next engineering (priority)

1. Optional CVAT pass on one crowded clip to tighten GT (reduce optimistic recall).  
2. Tune FP tradeoff per camera via env (`CONF_THRESHOLD`) if needed.  
3. Only then A/B YOLO26 or ByteTrack on identical annotations.
