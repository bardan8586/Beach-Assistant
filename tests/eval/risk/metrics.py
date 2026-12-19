"""
Risk / alert evaluation metrics.

Compares predicted alerts against annotated risk events or per-object risk labels.
Clearly intended for research prototypes — not certified drowning-rescue validation.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Set, Tuple

# (timestamp_ms, label, optional track_id)
RiskEvent = Tuple[float, str, Optional[int]]


def _normalize_label(label: str) -> str:
    return label.strip().lower()


def match_alerts(
    predicted: Sequence[RiskEvent],
    ground_truth: Sequence[RiskEvent],
    time_tolerance_ms: float = 2000.0,
    require_track_match: bool = False,
) -> Dict[str, object]:
    """
    Match predicted alerts to GT risk events within a time window.
    Labels must match (case-insensitive). Track IDs optional.
    """
    remaining = list(range(len(ground_truth)))
    tp = 0
    timing_errors: List[float] = []
    matches = []

    for p_idx, (p_t, p_label, p_tid) in enumerate(predicted):
        p_label = _normalize_label(p_label)
        best = None
        best_dt = None
        for gi in remaining:
            g_t, g_label, g_tid = ground_truth[gi]
            if _normalize_label(g_label) != p_label:
                continue
            if require_track_match and p_tid is not None and g_tid is not None and p_tid != g_tid:
                continue
            dt = abs(p_t - g_t)
            if dt <= time_tolerance_ms and (best_dt is None or dt < best_dt):
                best = gi
                best_dt = dt
        if best is not None and best_dt is not None:
            tp += 1
            remaining.remove(best)
            timing_errors.append(best_dt)
            matches.append(
                {
                    "pred_index": p_idx,
                    "gt_index": best,
                    "timing_error_ms": best_dt,
                    "label": p_label,
                }
            )

    fp = len(predicted) - tp
    fn = len(remaining)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "false_positive_alerts": fp,
        "missed_risk_events": fn,
        "alert_frequency_predicted": len(predicted),
        "alert_frequency_ground_truth": len(ground_truth),
        "mean_timing_error_ms": (
            sum(timing_errors) / len(timing_errors) if timing_errors else None
        ),
        "time_tolerance_ms": time_tolerance_ms,
        "matches": matches,
        "unmatched_gt_indices": remaining,
    }


def risk_label_confusion(
    pairs: Sequence[Tuple[str, str]],
) -> Dict[str, object]:
    """
    pairs: list of (predicted_label, ground_truth_label) for co-located objects.
    """
    labels: Set[str] = set()
    matrix: Dict[str, Dict[str, int]] = {}
    correct = 0
    for pred, gt in pairs:
        pred = _normalize_label(pred)
        gt = _normalize_label(gt)
        labels.add(pred)
        labels.add(gt)
        matrix.setdefault(gt, {})
        matrix[gt][pred] = matrix[gt].get(pred, 0) + 1
        if pred == gt:
            correct += 1
    total = len(pairs)
    return {
        "accuracy": correct / total if total else 0.0,
        "num_pairs": total,
        "confusion": matrix,
        "labels": sorted(labels),
    }


def summarize_risk(
    predicted_alerts: Sequence[RiskEvent],
    ground_truth_events: Sequence[RiskEvent],
    time_tolerance_ms: float = 2000.0,
    source_type: str = "unknown",
) -> Dict[str, object]:
    matched = match_alerts(
        predicted_alerts,
        ground_truth_events,
        time_tolerance_ms=time_tolerance_ms,
    )
    return {
        "disclaimer": (
            "Research metrics only. Not a validated autonomous drowning-rescue "
            "benchmark. Do not claim safety-critical accuracy from these numbers alone."
        ),
        "source_type": source_type,
        **matched,
    }
