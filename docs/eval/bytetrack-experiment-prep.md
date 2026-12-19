# Future ByteTrack experiment (preparation only)

**Status:** Documentation only. ByteTrack is **not** implemented or activated.

## Goal

Isolated A/B comparison:

| Side | Implementation |
|------|----------------|
| A (baseline) | Existing Norfair IoU `PersonTracker` |
| B (experiment) | Roboflow `trackers.ByteTrackTracker` via Supervision detections |

Preserve the **`PersonTracker` public interface** (`update(detections, timestamp) -> List[TrackedPerson]`) so `ai/main.py` can swap implementations behind a flag later without rewriting the pipeline.

## Python compatibility

| Requirement | Detail |
|-------------|--------|
| Current project venv | Mixed 3.9 / 3.13; default `ai/venv/bin/python` reports 3.9.6 |
| `trackers` package | Requires **Python ≥ 3.10** |
| Action before experiment | Deliberate new venv on ≥3.10; do **not** silent-migrate production |

## Dependencies (planned, not installed)

```text
supervision   # MIT
trackers      # Apache-2.0 — ByteTrackTracker, OC-SORT, etc.
```

Do **not** add these to `ai/requirements.txt` until the experiment is approved and Python ≥3.10 is ready.

Optional Roboflow Inference cloud APIs are **out of scope** (no paid / cloud dependency).

## Licensing

| Component | Licence | Notes |
|-----------|---------|--------|
| Norfair (current) | BSD-3-Clause family (verify pin) | Production baseline |
| Supervision | MIT | Detections container / viz |
| Roboflow `trackers` | Apache-2.0 | Clean-room ByteTrack etc. |
| Ultralytics YOLO | AGPL-3.0 | Detector licence unchanged |

## Tracking evaluation protocol

1. Freeze a labelled clip set with stable `track_id` in annotations (`real_annotated` preferred).
2. Run the **same** detections through Norfair and ByteTrack adapters.
3. Score with `tests/eval/runners/run_tracking_eval.py` (simplified metrics — **not** MOTA/IDF1).
4. Primary compare: `id_switches`, `track_fragmentation_events`, `continuity_ratio`, timing.
5. Keep Norfair as default unless ByteTrack wins on real data across ≥2 clips.

## Suggested adapter sketch (do not merge yet)

```python
# Experimental only — not wired
class PersonTracker:
    def __init__(self, backend: str = "norfair", **kwargs):
        ...
    def update(self, detections, timestamp=None):
        ...
```

Backend `"bytetrack"` would convert boxes → `supervision.Detections` → `ByteTrackTracker.update`, then map IDs back to `TrackedPerson`.

## Exit criteria to activate

- [ ] Python ≥3.10 eval venv documented
- [ ] Adapter behind interface, default still Norfair
- [ ] Side-by-side results in `docs/eval/results/`
- [ ] No regression on continuity / ID switches on real_annotated set
