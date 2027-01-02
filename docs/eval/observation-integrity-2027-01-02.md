# Observation integrity — 2027-01-02

## Why this comes before a new model

Beach Assistant's current image-space risk heuristics are a research prototype. A higher detection benchmark does not make risk classification reliable if the system attaches the wrong person, clock or observation to a signal. A lost track is not proof of a safe exit.

## Changes

- Decode and process frame zero, retain monotonically increasing video time even when a decoder returns invalid/repeated timestamps, and measure processing latency against a monotonic stopwatch rather than subtracting video seconds from Unix time.
- Use each person's own bbox center for temporal analysis, calibration and alerts. Keep annotation state and drift details per track.
- Associate poses against **all** current boxes, then run high-risk pose analysis only when the match is unique. Ambiguous overlapping boxes or multiple poses for one box are rejected.
- Keep Norfair's internal identity prediction for reassociation but don't publish its previous detection as a new observation or advance last-seen time. Experimental tracker backends are unchanged and need their own validation.
- Normalize lowercase pose actions; distinguish continuous observed struggle from time spent in another state; reset temporal evidence after >1 s gap. Speed-drop estimates use two non-overlapping five-second windows with minimum coverage, not an arbitrary frame count. These windows and the gap threshold are engineering defaults, not clinical thresholds.
- Separate pose and temporal risk factors in scoring. Return a bounded observation trail (x, y, video/stream time), track age and actual risk factors through the API to the focused-track panel. Do not claim metres, depth or true water exposure.
- Accept structured risk factors in alerts. Start cooldown after the first alert, require persistence at the current severity, and retain lost-track alerts explicitly as last-known observations needing human review. Alerts and scores remain heuristic; no alert is proof of safety.
- Playback ingest applies bounded backpressure and drains queued results at EOF; non-200/failed delivery fails the worker instead of silently reporting complete results. Live ingest remains lossy by design to keep latency bounded.
- Playback cannot read/modify live-camera calibration profiles or collect playback data into them. Calibration itself is still incomplete (verified exit signals absent).

## Local verification

- Existing and new unit/regression suite: see PR checks and local test output.
- Two-person synthetic integration test runs the full worker with deterministic detector boxes and the real Norfair, checking observed centers and time on frame indices 0/2/4, API validation and latency. This is **not** detection accuracy.
- Bundled COCO YOLOv8n ONNX model ran on a generated 8-frame clip (no people detected; this is a startup/EOF smoke test). No model weights changed or downloaded.
- Backend security tests and frontend lint/production build executed locally.
- Real stock videos and beach-trained `best.pt` are gitignored and not in this checkout. Prior proposal-aided labels and saved metrics are historical, not independent fresh validation.

## What still must be measured

1. Human-adjudicated boxes and track IDs on held-out fixed-camera beach footage, including small heads, foam, glare, crowd overlap, partial submersion and tracking gaps. Publish recall by apparent size and occlusion, false positives per minute, IDF1/HOTA and false alerts per hour. Do not use detector proposals as the entire ground truth.
2. Validate the trade-off of suppressing stale/predicted observations; quantify disappearance and reacquisition, compare Norfair/ByteTrack/BoT-SORT on identical frames and use an explicit missing-observation state where useful. Test alert persistence/acknowledgement lifecycle with actual operators.
3. Camera geometry: detect scene cuts, camera pan/tilt/zoom and motion; establish static-camera calibration and land/water masks. Estimate water-plane homography only with measured control points, known camera pose and a suitable planar approximation. Never infer ocean depth, current or actual speed from a single uncalibrated RGB clip.
4. Space-time model: use time-stamped x/y observations first; add calibrated world-plane x/y and confidence when supported. Use multi-view triangulation or calibrated synchronized sensors if true 3D is needed. Compare against known ground distances and motion; keep uncertain/far-away estimates out of safety claims. A moving drone clip requires its own stabilization/geometry experiment.
5. Test temporal action/pose heuristics against human-adjudicated normal and staged safe scenarios; do not stage real distress. A lifeguard-led, consented evaluation protocol is required before claiming any reliable safety capability.

The system is for human decision support and must not replace lifeguards or emergency services.
