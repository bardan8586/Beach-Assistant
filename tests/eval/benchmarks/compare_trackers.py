#!/usr/bin/env python3
"""
A/B tracking backends on full P0 videos, scored on the annotated keyframes.

Trackers must see every frame: feeding only the sparse annotated keyframes
leaves most tracks unconfirmed and produces meaningless numbers.

Usage (from repo root, Python 3.10+ venv with `trackers` + `ultralytics`):
  PYTHONPATH=. .venv-track/bin/python tests/eval/benchmarks/compare_trackers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import cv2
import numpy as np
import supervision as sv
import torch
import trackers
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.eval.tracking.metrics import summarize_tracking  # noqa: E402

CLIPS = ["children_ocean_swim", "crowd_sunny_waves", "crowd_tourists_swim"]
DATASET_BASE = ROOT / "tests" / "eval" / "datasets" / "real_beach"
WEIGHTS = ROOT / "ai" / "runs" / "detect" / "runs-mai600" / "roboflow_v2_yolov8n_e5" / "weights" / "best.pt"
CONF = 0.22


def track_obs(doc):
    return [
        (f["frame_index"], int(o["track_id"]), o["bbox"])
        for f in doc["frames"]
        for o in f["objects"]
        if o.get("track_id") is not None
    ]


def detect_all_frames(model, video_path: Path, last_frame: int, device: str):
    cap = cv2.VideoCapture(str(video_path))
    dets = []
    for fi in range(last_frame + 1):
        ok, frame = cap.read()
        if not ok:
            break
        res = model.predict(frame, conf=CONF, device=device, verbose=False)[0]
        if len(res.boxes):
            dets.append((fi, sv.Detections(
                xyxy=res.boxes.xyxy.cpu().numpy().astype(np.float32),
                confidence=res.boxes.conf.cpu().numpy().astype(np.float32),
                class_id=np.zeros(len(res.boxes), dtype=int),
            )))
        else:
            dets.append((fi, sv.Detections.empty()))
    cap.release()
    return dets


def make_trackers(fps: float):
    buffer = int(fps * 1.5)
    return {
        "ByteTrack": trackers.ByteTrackTracker(
            frame_rate=fps, track_activation_threshold=0.25, high_conf_det_threshold=0.35,
            minimum_consecutive_frames=1, minimum_iou_threshold=0.15, lost_track_buffer=buffer),
        "OC-SORT": trackers.OCSORTTracker(
            frame_rate=fps, high_conf_det_threshold=0.35,
            minimum_consecutive_frames=1, minimum_iou_threshold=0.15, lost_track_buffer=buffer),
        "BoT-SORT": trackers.BoTSORTTracker(
            frame_rate=fps, track_activation_threshold=0.25, high_conf_det_threshold=0.35,
            minimum_consecutive_frames=1, minimum_iou_threshold_first_assoc=0.15,
            enable_cmc=False, lost_track_buffer=buffer),
    }


def main() -> int:
    device = "mps" if torch.backends.mps.is_available() else ("cuda" if torch.cuda.is_available() else "cpu")
    model = YOLO(str(WEIGHTS))
    rows = []
    print(f"{'Clip':<22} {'Tracker':<14} {'Cont.':>6} {'ID_SW':>6} {'Frag':>5} {'Missed':>7} {'Matched':>8}")
    print("-" * 74)

    for clip in CLIPS:
        clip_dir = DATASET_BASE / clip
        ann = json.loads((clip_dir / "annotations.json").read_text())
        gt = track_obs(ann)
        key_frames = {f["frame_index"] for f in ann["frames"]}
        fps = float(ann.get("fps", 24.0))
        dets = detect_all_frames(model, ROOT / ann["video_path"], max(key_frames), device)

        results = [("Norfair (v2, multi-scale)", track_obs(json.loads((clip_dir / "predictions_tracking_v2.json").read_text())))]
        for name, trk in make_trackers(fps).items():
            obs = []
            for fi, det in dets:
                out = trk.update(det)
                if fi in key_frames and out.tracker_id is not None:
                    obs.extend(
                        (fi, int(tid), [float(x) for x in box])
                        for box, tid in zip(out.xyxy, out.tracker_id)
                        if tid is not None and int(tid) >= 0
                    )
            results.append((name, obs))

        for name, obs in results:
            s = summarize_tracking(obs, gt, iou_threshold=0.5)
            rows.append({"clip": clip, "tracker": name, **s})
            print(f"{clip:<22} {name[:14]:<14} {s['continuity_ratio']:>6.2f} {s['id_switches']:>6d} "
                  f"{s['track_fragmentation_events']:>5d} {s['missed_associations']:>7d} {s['matched_pairs']:>8d}")
        print("-" * 74)

    out = ROOT / "docs" / "eval" / "results" / "tracker_ab_fullvideo_p0.json"
    out.write_text(json.dumps(rows, indent=2))
    print(f"Saved {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
