"""
Detection metrics for Beach Assistant evaluation lab.

Computes IoU, precision, recall, F1, and AP/mAP when annotations allow.
Does not claim production safety accuracy.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

BBox = Sequence[float]  # x1, y1, x2, y2
Det = Tuple[BBox, float, str]  # bbox, conf, class_name
GT = Tuple[BBox, str]  # bbox, class_name


def iou(a: BBox, b: BBox) -> float:
    xA = max(a[0], b[0])
    yA = max(a[1], b[1])
    xB = min(a[2], b[2])
    yB = min(a[3], b[3])
    inter = max(0.0, xB - xA) * max(0.0, yB - yA)
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return float(inter / union) if union > 0 else 0.0


def match_detections(
    preds: Sequence[Det],
    gts: Sequence[GT],
    iou_threshold: float = 0.5,
    class_sensitive: bool = True,
) -> Dict[str, object]:
    """
    Greedy match predictions to ground truth by descending confidence then IoU.
    Returns TP/FP/FN counts and per-match details.
    """
    remaining = list(range(len(gts)))
    ordered = sorted(enumerate(preds), key=lambda t: t[1][1], reverse=True)
    matches = []
    tp = fp = 0

    for pred_idx, (bbox, conf, cls) in ordered:
        best_iou = 0.0
        best_gt = None
        for gi in remaining:
            gt_bbox, gt_cls = gts[gi]
            if class_sensitive and cls != gt_cls:
                continue
            score = iou(bbox, gt_bbox)
            if score > best_iou:
                best_iou = score
                best_gt = gi
        if best_gt is not None and best_iou >= iou_threshold:
            tp += 1
            remaining.remove(best_gt)
            matches.append(
                {
                    "pred_index": pred_idx,
                    "gt_index": best_gt,
                    "iou": best_iou,
                    "confidence": conf,
                    "class_name": cls,
                }
            )
        else:
            fp += 1

    fn = len(remaining)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "matches": matches,
        "unmatched_gt_indices": remaining,
    }


def precision_recall_f1(tp: int, fp: int, fn: int) -> Dict[str, float]:
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (
        (2 * precision * recall / (precision + recall))
        if (precision + recall)
        else 0.0
    )
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def average_precision(
    preds: Sequence[Det],
    gts: Sequence[GT],
    iou_threshold: float = 0.5,
    class_name: Optional[str] = None,
) -> float:
    """
    Single-class AP via precision-recall curve (11-point-style interpolation
    over sorted predictions). If class_name is None, uses all classes as one.
    Returns 0.0 when there are no ground-truth instances.
    """
    if class_name is not None:
        preds = [p for p in preds if p[2] == class_name]
        gts = [g for g in gts if g[1] == class_name]

    if not gts:
        return 0.0

    ordered = sorted(preds, key=lambda p: p[1], reverse=True)
    remaining = list(range(len(gts)))
    tps: List[int] = []
    fps: List[int] = []

    for bbox, conf, cls in ordered:
        best_iou = 0.0
        best_gt = None
        for gi in remaining:
            gt_bbox, gt_cls = gts[gi]
            if class_name is None and cls != gt_cls:
                # multi-class bagged AP still requires class match
                continue
            if class_name is not None and gt_cls != class_name:
                continue
            score = iou(bbox, gt_bbox)
            if score > best_iou:
                best_iou = score
                best_gt = gi
        if best_gt is not None and best_iou >= iou_threshold:
            remaining.remove(best_gt)
            tps.append(1)
            fps.append(0)
        else:
            tps.append(0)
            fps.append(1)

    if not tps:
        return 0.0

    cum_tp = 0
    cum_fp = 0
    recalls = []
    precisions = []
    n_gt = len(gts)
    for t, f in zip(tps, fps):
        cum_tp += t
        cum_fp += f
        recalls.append(cum_tp / n_gt)
        precisions.append(cum_tp / (cum_tp + cum_fp))

    # All-point interpolation
    ap = 0.0
    for t in [i / 10 for i in range(11)]:
        candidates = [p for p, r in zip(precisions, recalls) if r >= t]
        ap += max(candidates) if candidates else 0.0
    return ap / 11.0


def mean_average_precision(
    frame_pairs: Iterable[Tuple[Sequence[Det], Sequence[GT]]],
    iou_threshold: float = 0.5,
    classes: Optional[Sequence[str]] = None,
) -> Dict[str, float]:
    """
    Aggregate preds/gts across frames, compute per-class AP, then mAP.
    """
    all_preds: List[Det] = []
    all_gts: List[GT] = []
    for preds, gts in frame_pairs:
        all_preds.extend(preds)
        all_gts.extend(gts)

    if classes is None:
        classes = sorted({g[1] for g in all_gts} | {p[2] for p in all_preds})

    per_class = {}
    for cls in classes:
        per_class[cls] = average_precision(
            all_preds, all_gts, iou_threshold=iou_threshold, class_name=cls
        )

    vals = list(per_class.values())
    return {
        "mAP": sum(vals) / len(vals) if vals else 0.0,
        "AP_per_class": per_class,  # type: ignore[dict-item]
        "iou_threshold": iou_threshold,
        "num_classes": len(classes),
    }


def summarize_detection_run(
    frame_results: Sequence[Dict[str, object]],
    iou_threshold: float = 0.5,
) -> Dict[str, object]:
    """Aggregate per-frame match dicts into overall PR/F1."""
    tp = sum(int(r["tp"]) for r in frame_results)
    fp = sum(int(r["fp"]) for r in frame_results)
    fn = sum(int(r["fn"]) for r in frame_results)
    prf = precision_recall_f1(tp, fp, fn)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        **prf,
        "iou_threshold": iou_threshold,
        "num_frames": len(frame_results),
    }
