"""
Tracking continuity metrics for Beach Assistant.

These are simplified research metrics for ID stability and fragmentation.
They are NOT official MOTA or IDF1 scores — do not label them as such.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

from ..detection.metrics import iou

# (frame_index, track_id, bbox)
TrackObs = Tuple[int, int, Sequence[float]]
# (frame_index, gt_track_id, bbox)
GTObs = Tuple[int, int, Sequence[float]]


def _frame_map(obs: Sequence[TrackObs]) -> Dict[int, List[Tuple[int, Sequence[float]]]]:
    out: Dict[int, List[Tuple[int, Sequence[float]]]] = defaultdict(list)
    for frame_i, tid, bbox in obs:
        out[frame_i].append((tid, bbox))
    return out


def associate_tracks(
    predictions: Sequence[TrackObs],
    ground_truth: Sequence[GTObs],
    iou_threshold: float = 0.5,
) -> Dict[str, object]:
    """
    Per-frame greedy IoU association between predicted and GT tracks.
    Builds a GT-track -> pred-track history used for switch / fragment counts.
    """
    pred_by_f = _frame_map(predictions)
    gt_by_f = _frame_map(ground_truth)
    frames = sorted(set(pred_by_f) | set(gt_by_f))

    # gt_id -> list of predicted ids over time (None if unmatched that frame)
    gt_hist: Dict[int, List[Optional[int]]] = defaultdict(list)
    matched_pairs = 0
    missed = 0
    false_tracks = 0

    for f in frames:
        gts = gt_by_f.get(f, [])
        preds = list(pred_by_f.get(f, []))
        used_pred = set()

        # sort GT by id for stability
        for gt_id, gt_bbox in sorted(gts, key=lambda x: x[0]):
            best_iou = 0.0
            best_pid = None
            best_idx = None
            for idx, (pid, pb) in enumerate(preds):
                if idx in used_pred:
                    continue
                score = iou(gt_bbox, pb)
                if score > best_iou:
                    best_iou = score
                    best_pid = pid
                    best_idx = idx
            if best_idx is not None and best_iou >= iou_threshold:
                used_pred.add(best_idx)
                gt_hist[gt_id].append(best_pid)
                matched_pairs += 1
            else:
                gt_hist[gt_id].append(None)
                missed += 1

        false_tracks += len(preds) - len(used_pred)

    return {
        "gt_histories": dict(gt_hist),
        "matched_pairs": matched_pairs,
        "missed_associations": missed,
        "false_track_observations": false_tracks,
        "num_frames": len(frames),
    }


def count_id_switches(gt_histories: Dict[int, List[Optional[int]]]) -> int:
    """
    ID switch: consecutive non-null predicted IDs for the same GT track differ.
    """
    switches = 0
    for hist in gt_histories.values():
        prev = None
        for pid in hist:
            if pid is None:
                continue
            if prev is not None and pid != prev:
                switches += 1
            prev = pid
    return switches


def count_fragmentation(gt_histories: Dict[int, List[Optional[int]]]) -> int:
    """
    Fragmentation: number of times a GT track goes from matched -> unmatched
    -> matched again (extra track fragments beyond the first).
    """
    fragments = 0
    for hist in gt_histories.values():
        seen_match = False
        in_gap = False
        for pid in hist:
            if pid is not None:
                if in_gap and seen_match:
                    fragments += 1
                seen_match = True
                in_gap = False
            else:
                if seen_match:
                    in_gap = True
    return fragments


def track_continuity_ratio(gt_histories: Dict[int, List[Optional[int]]]) -> float:
    """Fraction of GT observations that were matched to some prediction."""
    total = 0
    matched = 0
    for hist in gt_histories.values():
        for pid in hist:
            total += 1
            if pid is not None:
                matched += 1
    return matched / total if total else 0.0


def summarize_tracking(
    predictions: Sequence[TrackObs],
    ground_truth: Sequence[GTObs],
    iou_threshold: float = 0.5,
) -> Dict[str, object]:
    assoc = associate_tracks(predictions, ground_truth, iou_threshold=iou_threshold)
    histories = assoc["gt_histories"]  # type: ignore[assignment]
    assert isinstance(histories, dict)
    switches = count_id_switches(histories)
    fragments = count_fragmentation(histories)
    continuity = track_continuity_ratio(histories)

    return {
        "metric_family": "beach_assistant_simplified_tracking_v1",
        "disclaimer": (
            "Not official MOTA/IDF1. Simplified continuity / ID-switch / "
            "fragmentation metrics for research comparison only."
        ),
        "iou_threshold": iou_threshold,
        "id_switches": switches,
        "track_fragmentation_events": fragments,
        "continuity_ratio": continuity,
        "missed_associations": assoc["missed_associations"],
        "false_track_observations": assoc["false_track_observations"],
        "matched_pairs": assoc["matched_pairs"],
        "num_frames": assoc["num_frames"],
        "num_gt_tracks": len(histories),
    }
