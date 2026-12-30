#!/usr/bin/env bash
# ===========================================================================
# Beach Assistant — LOCAL OpenCV demo
# ===========================================================================
# Opens an OpenCV window and runs the FULL AI pipeline (detection, tracking,
# pose, risk, alerts, overlays) on a video file. No backend / web needed.
#
# Usage:
#   ./scripts/demo_local.sh                      # uses tests/data/new.mp4
#   ./scripts/demo_local.sh tests/data/new.mp4   # explicit video
#   ./scripts/demo_local.sh /abs/path/clip.mp4
#
# Tunables (env):
#   CONF_THRESHOLD=0.35   detection confidence (lower = more boxes on far/sparse swimmers)
#   FRAME_SKIP=2          process every Nth frame (higher = faster, choppier)
#
# Press Q or Esc in the window to quit.
# ===========================================================================
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VIDEO="${1:-tests/data/new.mp4}"

# Resolve relative paths against the repo root so it works from any cwd.
case "$VIDEO" in
  /*) : ;;
  *)  VIDEO="$REPO/$VIDEO" ;;
esac

if [[ ! -f "$VIDEO" ]]; then
  echo "❌ Video not found: $VIDEO" >&2
  echo "   Put a clip in tests/data/ or pass a path: ./scripts/demo_local.sh path/to/clip.mp4" >&2
  exit 1
fi

export CONF_THRESHOLD="${CONF_THRESHOLD:-0.35}"
export FRAME_SKIP="${FRAME_SKIP:-2}"

echo "============================================================"
echo "🏖️  Beach Assistant — LOCAL OpenCV demo"
echo "============================================================"
echo "Video:           $VIDEO"
echo "CONF_THRESHOLD:  $CONF_THRESHOLD   (lower = keep more far/small swimmers)"
echo "FRAME_SKIP:      $FRAME_SKIP"
echo "============================================================"

exec python3 "$REPO/ai/scripts/demo_opencv_window.py" "$VIDEO" --pipeline
