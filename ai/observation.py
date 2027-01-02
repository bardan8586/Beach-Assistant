"""Frame-local observation helpers. All positions are image pixels, not metres."""
from __future__ import annotations

import math
from typing import Iterable

import numpy as np


def bbox_center(bbox: tuple[int, int, int, int]) -> tuple[int, int]:
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) // 2, (y1 + y2) // 2)


def playback_timestamp(frame_index: int, position_ms: float, fps: float,
                       previous: float | None) -> float:
    """Prefer decoder presentation time; advance by frame duration on bad timestamps."""
    fps = fps if math.isfinite(fps) and fps > 0 else 30.0
    candidate = position_ms / 1000
    if math.isfinite(candidate) and candidate >= 0 and (previous is None or candidate > previous):
        return candidate
    return frame_index / fps if previous is None else previous + 1 / fps


def match_poses(poses: Iterable[np.ndarray], people: Iterable, min_visible: int = 3):
    """Associate each pose to at most one track; abstain on ambiguous overlap.

    A pose centroid must be inside exactly one observed person's box and most
    visible keypoints must lie inside it. Never assign a nearby person's pose
    to a high-risk track simply because that track is the nearest candidate.
    """
    people = list(people)
    candidates = {}
    for keypoints in poses:
        kp = np.asarray(keypoints)
        if kp.ndim != 2 or kp.shape[1] < 3:
            continue
        visible = kp[np.isfinite(kp[:, :3]).all(axis=1) & (kp[:, 2] > 0.3), :2]
        if len(visible) < min_visible:
            continue
        cx, cy = visible.mean(axis=0)
        matches = []
        for person in people:
            x1, y1, x2, y2 = person.bbox
            inside = ((visible[:, 0] >= x1) & (visible[:, 0] <= x2) &
                      (visible[:, 1] >= y1) & (visible[:, 1] <= y2))
            if x1 <= cx <= x2 and y1 <= cy <= y2 and inside.mean() >= 0.6:
                matches.append(person.track_id)
        if len(matches) == 1:
            candidates.setdefault(matches[0], []).append(keypoints)
    return {tid: matches[0] for tid, matches in candidates.items() if len(matches) == 1}
