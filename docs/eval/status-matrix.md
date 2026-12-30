# Capability status matrix (Intelligence Upgrade 1.0)

Legend:

1. **Implemented and verified** — code exists; smoke validation passed in Upgrade 1.0  
2. **Implemented but not fully validated** — wired in product path; lacks rigorous real-annotated metrics  
3. **Experimental** — isolated tooling; not production default  
4. **Planned / not implemented** — docs only or incomplete

| Capability | Status | Notes |
|------------|--------|-------|
| YOLOv8 detection (`ai/detector.py`) | 2 | Production baseline; domain fine-tune exists; no formal beach mAP yet |
| Fine-tuned `best.pt` as default when present | 2 | Config preference verified; weights not modified in Upgrade 1.0 |
| Norfair IoU `PersonTracker` | 1 | Import + construct verified on `ai/venv` Python 3.9; config wired from `ai/config.py` |
| Config → tracker thresholds | 1 | `MAX_STALENESS`, `TRACKER_IOU_THRESHOLD` passed in `ai/main.py` |
| `norfair` in `ai/requirements.txt` | 1 | Declared `norfair==2.2.0`; installed in AI venv (3.9) |
| Filter / scene / zone heuristics | 2 | Used in demos; not scored in eval lab yet |
| Behavior analyzer | 2 | Heuristic |
| Risk engine + alert hysteresis | 2 | Heuristic; risk eval runner exists for annotated events only |
| Pose analyzer drowning cues | 2 / partial | Some features stubbed; not validated for safety claims |
| AdvancedTracker ReID association | 4 | Code present; not production ID backend |
| Upload → ingest → WebSocket → dashboard | 2 | Prior uncommitted work preserved; full E2E not re-run in Upgrade 1.0 validation (see report) |
| Detection eval runners (PR/F1/mAP) | 1 | Synthetic smoke passed |
| Tracking eval (simplified, not MOTA/IDF1) | 1 | Synthetic smoke passed |
| Risk/alert eval | 1 | Synthetic smoke passed |
| FiftyOne importer | 3 | Optional; not installed in production deps; not required to run app |
| YOLO26n benchmark interface | 3 | Compares prediction JSON only; no weight download; no production swap |
| Real ByteTrack (`trackers`) | 4 | Prep doc only; needs Python ≥3.10 |
| `real_annotated` beach datasets | 4 | Folder convention documented; not populated |
| Formal CI | 4 | Not present |
| Autonomous rescue claims | — | **Out of scope / not claimed** |

See also: [intelligence-upgrade-1.0-report.md](./intelligence-upgrade-1.0-report.md).
