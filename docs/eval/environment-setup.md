# Environment setup (Intelligence Upgrade 1.0)

Documented after inspecting the live Beach Assistant workspace. **Do not recreate or switch Python versions silently.**

## Observed local state (audit snapshot)

| Item | Value |
|------|--------|
| Repo | `/Users/.../Beach Assistant` |
| System `python3` | 3.13.x available on host |
| `ai/venv/bin/python` | Reports **3.9.6** (symlink mess; also contains `python3.13`) |
| `ai/venv` site-packages | Mixed `lib/python3.9` and `lib/python3.13` |
| Production detector | Ultralytics YOLO via `ai/detector.py` |
| Installed ultralytics (3.13 path) | 8.4.9 (AGPL-3.0) |
| Norfair before fix | **Missing** from `ai/requirements.txt` and often from venv |
| Norfair pin | `norfair==2.2.0` (also in root `requirements.txt`) |
| Install tip | Use `ai/venv/bin/python3.9 -m pip install norfair==2.2.0` — `python3.13 -m pip` may fail building numpy deps on this machine |

## Production AI install (reproducible)

Prefer installing into the interpreter you actually run:

```bash
cd ai
# Use the existing venv — do not recreate unless you intentionally migrate Python
source venv/bin/activate

# Prefer the interpreter that already has ultralytics if the default is broken:
#   ./venv/bin/python3.13 -m pip install -r requirements.txt
python -m pip install -r requirements.txt
```

`ai/requirements.txt` now declares:

- `ultralytics>=8.0.0,<9.0.0`
- `torch`, `opencv-python`, `numpy`, `requests`
- **`norfair==2.2.0`** (required by `ai/tracker.py`)

Root `requirements.txt` / `requirements-minimal.txt` still pin older stacks for historical MVP installs. Prefer **`ai/requirements.txt`** for the AI worker.

## Tracker configuration wiring

`ai/config.py` exposes:

- `MAX_STALENESS` (default `1.0`)
- `TRACKER_IOU_THRESHOLD` (default `0.2`)

`ai/main.py` now passes these into `PersonTracker(...)`. Override via env:

```bash
export MAX_STALENESS=1.0
export TRACKER_IOU_THRESHOLD=0.2
```

## Optional tools (not production)

| Tool | Install | Notes |
|------|---------|--------|
| Eval lab | stdlib + existing AI deps for runners that only score JSON | No extra packages for metric runners |
| FiftyOne | `tests/eval/fiftyone/requirements-fiftyone.txt` | Apache-2.0; optional UI |
| YOLO26n weights | Manual local file only | AGPL-3.0; **no auto-download** |
| Roboflow `trackers` ByteTrack | **Not installed** | Needs Python ≥3.10; see `bytetrack-experiment-prep.md` |

## Python compatibility note

- Current production path still runs under the existing venv (do not silent-upgrade).
- Future ByteTrack via `trackers` package requires **Python ≥ 3.10**. Plan a deliberate venv migration before that experiment — not part of Upgrade 1.0 activation.
