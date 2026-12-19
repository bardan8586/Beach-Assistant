#!/usr/bin/env python3
"""
OpenCV window demo for local viewing.

Default mode (no flags): raw playback only — decodes video fast and does NOT run YOLO,
tracking, heatmap, or alerts. That is intentional for a lightweight smoke test.

For the full on-screen pipeline (bounding boxes, heatmap, risk overlays — same as
when you tick “OpenCV window” in the app), use --pipeline to run ai/main.py.

Usage:
  python ai/scripts/demo_opencv_window.py /path/to/video.mp4
  python ai/scripts/demo_opencv_window.py /path/to/video.mp4 --pipeline
  python ai/scripts/demo_opencv_window.py 0          # webcam (preview mode only)

Press Q or Esc to quit (preview mode).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


def _repo_root() -> Path:
    # ai/scripts/this_file -> parents[2] = repo root (Beach Assistant)
    return Path(__file__).resolve().parents[2]


def _pick_python(ai_dir: Path) -> Path:
    venv = ai_dir / "venv" / "bin" / "python"
    if venv.is_file():
        return venv
    return Path(sys.executable)


def run_full_pipeline(video_path: Path, *, send_backend: bool) -> int:
    repo = _repo_root()
    ai_dir = repo / "ai"
    main_py = ai_dir / "main.py"
    if not main_py.is_file():
        print(f"Cannot find AI entrypoint: {main_py}", file=sys.stderr)
        return 1

    py = _pick_python(ai_dir)
    env = os.environ.copy()
    env["SHOW_WINDOW"] = "true"
    env["SEND_TO_BACKEND"] = "true" if send_backend else "false"
    env.setdefault("FRAME_SKIP", os.environ.get("FRAME_SKIP", "2"))

    print()
    print("=" * 60)
    print("FULL PIPELINE (ai/main.py) — detection, tracking, heatmap, overlays")
    print("=" * 60)
    print(f"Python: {py}")
    print(f"Video:  {video_path}")
    print(f"SEND_TO_BACKEND={env['SEND_TO_BACKEND']}  (set --send-backend to ingest + WS)")
    print("Press Q in the OpenCV window or Ctrl+C in this terminal to stop.")
    print("=" * 60)
    print()

    # main.py cwd is ai/; resolve path so repo-relative args still work.
    video_arg = str(video_path.expanduser().resolve())

    proc = subprocess.run(
        [str(py), str(main_py), video_arg],
        cwd=str(ai_dir),
        env=env,
    )
    return proc.returncode


def preview_only(src: str) -> int:
    try:
        import cv2
    except ImportError:
        print("OpenCV is not installed. Run: pip install opencv-python", file=sys.stderr)
        return 1

    cap_src: str | int
    if len(src) == 1 and src.isdigit():
        cap_src = int(src)
    else:
        cap_src = src

    cap = cv2.VideoCapture(cap_src)
    if not cap.isOpened():
        print(f"Could not open: {src}", file=sys.stderr)
        return 1

    win = "Beach Assistant — preview only (no AI)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    frame_i = 0
    print()
    print("Preview mode: raw decode only — NO detection / tracking / heatmap.")
    print("Use:  python ai/scripts/demo_opencv_window.py <video> --pipeline")
    print("Window opened. Press Q or Esc to quit.")
    print()

    while True:
        ok, frame = cap.read()
        if not ok:
            print("End of stream.")
            break
        frame_i += 1
        cv2.putText(
            frame,
            "PREVIEW ONLY — NO AI (use --pipeline for full overlays)",
            (12, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 180, 255),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            f"frame {frame_i} | Q=quit",
            (12, 52),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (220, 220, 220),
            2,
            cv2.LINE_AA,
        )
        cv2.imshow(win, frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q"), 27):
            break

    cap.release()
    cv2.destroyAllWindows()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="OpenCV window: raw preview or full AI pipeline (see --pipeline)."
    )
    parser.add_argument(
        "source",
        nargs="?",
        default=None,
        help="Video file path, or a single digit for webcam (e.g. 0)",
    )
    parser.add_argument(
        "--pipeline",
        action="store_true",
        help="Run ai/main.py with SHOW_WINDOW=true (full overlays; needs torch/ultralytics in ai venv).",
    )
    parser.add_argument(
        "--send-backend",
        action="store_true",
        help="With --pipeline, also SEND_TO_BACKEND=true (requires API running).",
    )
    args = parser.parse_args()

    if args.source is None:
        parser.print_help()
        return 2

    if args.pipeline:
        if len(args.source) == 1 and args.source.isdigit():
            print(
                "--pipeline expects a video file path (webcam not wired here). "
                "Use preview mode without --pipeline for camera 0.",
                file=sys.stderr,
            )
            return 2
        vp = Path(args.source).expanduser()
        if not vp.is_file():
            print(f"Video not found: {vp}", file=sys.stderr)
            return 1
        return run_full_pipeline(vp, send_backend=args.send_backend)

    return preview_only(args.source)


if __name__ == "__main__":
    raise SystemExit(main())
