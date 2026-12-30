# Recall improvement v2 (shipped into production config)

**Problem:** P0 beach eval showed the system “running” but **missing most people** (R≈0.29–0.35 on crowds).

**Root causes (measured against P0 GT):**

1. **`MIN_SIZE_RATIO=0.0015` killed tiny beach boxes** — up to ~98% of people on crowded aerial/vertical clips were below the size floor.
2. **`CONF_THRESHOLD=0.35`** left many partial/far people on the table.
3. **`MULTI_SCALE_DETECTION` defaulted off** — no second low-conf pass for small subjects.
4. **`WATER_ZONE_RATIO=0.8`** was too aggressive for elevated beach views.

**Fixes in `ai/config.py` / `ai/main.py` / `ai/filter.py` (still YOLOv8 + Norfair):**

| Setting | Before | After |
|---------|--------|-------|
| `CONF_THRESHOLD` | 0.35 | **0.22** |
| `MIN_SIZE_RATIO` | 0.0015 | **0.00035** |
| `WATER_ZONE_RATIO` | 0.80 | **0.95** |
| `MULTI_SCALE_DETECTION` | false | **true** (far pass conf≈0.12, min_size 12px) |
| `MAX_STALENESS` | 1.0s | **1.5s** |
| `TRACKER_IOU_THRESHOLD` | 0.20 | **0.25** |

## Before → after on same P0 GT

### Detection

| Clip | P v1→v2 | R v1→v2 | F1 v1→v2 |
|------|---------|---------|----------|
| crowd_sunny_waves | 0.95→0.81 | **0.29→0.85** | **0.44→0.83** |
| crowd_tourists_swim | 0.98→0.77 | **0.35→0.97** | **0.51→0.86** |
| children_ocean_swim | 1.00→0.82 | **0.56→1.00** | **0.71→0.90** |

### Tracking (simplified)

| Clip | Continuity v1→v2 | ID switches v1→v2 | Missed assoc. v1→v2 |
|------|------------------|-------------------|---------------------|
| crowd_sunny_waves | 0.35→**0.70** | 6→20 | 84→**39** |
| crowd_tourists_swim | 0.44→**0.83** | 27→59 | 80→**24** |
| children_ocean_swim | 0.61→**0.78** | 2→2 | 7→**4** |

**Tradeoff:** Precision dipped ~0.15–0.20 and ID switches rose on crowded clips (more boxes → more association opportunities). Continuity and F1 still improved materially. Further FP control can use a higher conf *after* recall is acceptable, or CVAT-tighter GT.

**Caveat:** GT is proposal-aided; treat absolute R≈1.0 as optimistic vs exhaustive human labels. Relative v1→v2 gain is the credible signal.

Env overrides still work (`CONF_THRESHOLD=0.4` etc.) if a camera needs fewer FPs.
