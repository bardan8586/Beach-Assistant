# Beach Assistant

Computer-vision prototype that flags early beach-risk signals from surf life saving club camera footage. It detects people, keeps track IDs, scores risk, and shows the result on a React dashboard.

This is a decision-support tool. It does not replace a lifeguard.

Software architecture: [`docs/architecture/`](docs/architecture/README.md).  
Evaluation lab (Intelligence Upgrade 1.0): [`docs/eval/`](docs/eval/) · [Upgrade report](docs/eval/intelligence-upgrade-1.0-report.md).

## What is in the repo

| Piece | Path | Role |
|---|---|---|
| Detector | `ai/detector.py`, `ai/classes.py` | YOLOv8. Duplicate Roboflow labels collapse to drowning, out_of_water, swimming, person |
| Tracker | `ai/tracker.py` | Norfair IoU by default. Optional `TRACKER_BACKEND` values: `botsort`, `bytetrack`, `ocsort` |
| Pipeline | `ai/main.py` | Detect, track, risk, alerts, non-blocking ingest |
| API | `backend/` | FastAPI, WebSockets, optional MongoDB, JSONL playback, ingest token, video ID checks |
| Dashboard | `frontend/` | React 19, Vite, TypeScript, Zustand, Tailwind |
| Train / eval | `ai/scripts/`, `tests/eval/` | Remap labels, train, evaluate, benchmark latency, tracker/detector A/B |

The recorded training run is `ai/runs/detect/runs-mai600/roboflow_v2_yolov8n_e5/args.yaml`: YOLOv8n, 5 epochs, CPU, batch 8, the 7-name Roboflow set. The report lists validation precision 0.642, recall 0.572, mAP50 0.614, mAP50-95 0.321. Those weights (`best.pt`) and the images under `ai/datasets/` are gitignored, so this checkout cannot repeat that number. Do not treat the recorded table as a new measurement. If `best.pt` is missing, the worker loads `yolov8n.pt`. Set `MODEL_URL` or `HF_MODEL_REPO` to point at beach weights instead.

## Local run

```bash
# API
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Dashboard
cd frontend
npm install
npm run dev

# AI worker dependencies (the API spawns ai/main.py with this interpreter if ai/venv exists)
cd ai
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Open http://localhost:5173 . Upload an MP4. The API saves it, starts `ai/main.py`, and broadcasts `frame_result` messages on `/ws/feed`.

MongoDB is optional. If `MONGODB_URL` is down, the API logs a warning and keeps serving uploads, JSONL results, and WebSockets.

## Environment

Copy `.env.example`. The names that matter:

- Backend: `PORT`, `MONGODB_URL`, `ALLOWED_ORIGINS`, `MAX_UPLOAD_VIDEO_BYTES`, `BACKEND_URL`, `INGEST_TOKEN`, `MAX_CONCURRENT_JOBS`, `BEACH_DEFAULT_LAT`, `BEACH_DEFAULT_LON`, `BEACH_DEFAULT_LABEL`
- AI: `MODEL_NAME`, `FRAME_SKIP`, `INFERENCE_IMGSZ`, `HALF_PRECISION`, `ENABLE_POSE`, `CONF_THRESHOLD`, `TRACKER_IOU_THRESHOLD`, `TRACKER_BACKEND`, `SHOW_WINDOW`, `SEND_TO_BACKEND`, `INGEST_TOKEN`
- Frontend (Vite, baked in at build time): `VITE_API_URL`, `VITE_WS_URL`

`ENABLE_POSE` defaults to false. The old default loaded a second pose model on CPU. Set it to `true` to turn that back on.

`TRACKER_IOU_THRESHOLD` is a Norfair distance (`1 - IoU`). The default is 0.70, so a match needs IoU of about 0.30. The previous 0.2 required IoU of 0.8, which dropped IDs between skipped frames.

When `INGEST_TOKEN` is set, `/api/data/ingest` requires the `X-Ingest-Token` header. `ENVIRONMENT=production` refuses to start without that token.

## Train and evaluate

```bash
# Needs ROBOFLOW_API_KEY and a local dataset download
python ai/scripts/download_roboflow_dataset.py
python ai/scripts/prepare_dataset.py
python ai/scripts/train.py --device 0 --epochs 50 --batch 16   # GPU
python ai/scripts/evaluate.py --weights path/to/best.pt --data ai/datasets/roboflow-drowning-4cls/data.yaml
python ai/scripts/benchmark_inference.py
```

`prepare_dataset.py` rewrites the 7 duplicate names into 4 class ids. `train.py` uses a lower fine-tune learning rate and a cosine schedule. The recorded 5-epoch run spent 3 epochs in warmup at `lr0=0.01`, which is a poor fine-tune setup. A new mAP only exists after you run `evaluate.py` on real weights.

Latency measured on this workspace (Intel Xeon, CPU, public `yolov8n.pt`, 1280x720 random frames, 16 frames after warmup, not the fine-tuned beach weights): 18.2 ms/frame at imgsz 640 (54.9 FPS) and 10.0 ms/frame at imgsz 416. Adding the old headless `cv2.waitKey(100)` back onto the 640 timing drops that to 8.5 FPS. Batch 4 and ONNX were slower on this CPU (30.0 ms and 56.0 ms). The self-reported 2.2 FPS upload figure was not reproduced. Full table: `docs/evaluation/benchmark.md`.

P0 tracker and detector A/B notes live under `docs/eval/` and `tests/eval/`.

## Tests

```bash
pip install pytest numpy requests pydantic pydantic-settings
python -m pytest tests -q
cd backend && python -m pytest tests -q

cd frontend && npm run lint && npm run build
```

## Deploy

The frontend stays on Vercel. Render's free web service uses `Dockerfile.render` and ONNX Runtime (`ai/models/yolov8n.onnx`), with no torch in that image. `Dockerfile` is still the torch image for a local or GPU machine. Deploy steps are in [docs/DEPLOY.md](docs/DEPLOY.md).

Local full stack (API+AI, dashboard, MongoDB):

```bash
INGEST_TOKEN=$(openssl rand -hex 32) docker compose up --build
# Dashboard: http://localhost:8080   API: http://localhost:8000/docs
```

No hosting account is created from this repository.
