# Upgrade 1.1 — Priority 1 E2E notes (2026-12-06)

## Environment

| Service | URL | Status |
|---------|-----|--------|
| Backend | `http://127.0.0.1:8000` | Healthy (`database: disconnected` — Mongo DNS fail; JSONL path still works) |
| Dashboard | `http://127.0.0.1:5173/` | Vite ready; UI loads with decision-support disclaimer |
| AI worker | `ai/venv` via video process spawn | Completed `return_code: 0` |

## API end-to-end (verified)

1. `GET /health` → `{"status":"healthy","database":"disconnected"}`
2. `POST /api/video/upload` with `tests/data/new.mp4`  
   → `video_id=45591498-0bb6-4bcb-83d4-1c45a3ad0557`, 1280×720, 10.0s
3. `POST /api/video/process/{id}?camera_id=upload_45591498` → processing started
4. Status polled → **`completed`** (~16s wall)
5. `GET /api/video/{id}/results` → **120 frames**, scene on all frames, swimmers present

### Result snapshot (not ground-truth accuracy)

| Metric | Value |
|--------|-------|
| Frames | 120 |
| Swimmer observations | 294 |
| Unique track IDs | **58** on a 10s clip |
| Alert observations | 0 |

**Hypothesis (not proof):** 58 unique track IDs in ~10s *suggests* fragmentation / unstable association, but does **not** prove it until compared to manually annotated swimmer identities and continuity (Priority 3–4). Do not “fix” with ByteTrack until that measurement exists.

## Dashboard (partial)

- Page title **Beach Safety Monitor** loads.
- Copy states: *“AI-assisted only — not a substitute for direct supervision”*.
- Idle state correct before upload (no tracks / no priority alerts).
- Full browser drag-upload + live overlay sync was **not** automated in this pass; API path proves backend↔AI↔results. Manual: open `http://127.0.0.1:5173/`, drag `tests/data/new.mp4`.

## What this does / does not prove

| Proves | Does not prove |
|--------|----------------|
| Upload → process → results JSONL path works with current uncommitted stack | Real beach detection accuracy |
| Dashboard process can start against local API | Alert quality (0 alerts on this clip) |
| Mongo downtime does not block core playback analysis | Tracking continuity (58 IDs suggests the opposite) |

## Next (Priority 2+)

See [intelligence-upgrade-1.1-plan.md](./intelligence-upgrade-1.1-plan.md) and [../tests/eval/datasets/footage_inventory.md](../../tests/eval/datasets/footage_inventory.md).
