"""
Compact confusion matrices for Beach Assistant eval (stdlib only).

Space-efficient: store integer counts + optional ASCII table.
No sklearn / pandas / plot libs required.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .metrics import Det, GT, iou, match_detections

# Sentinel labels for detection outcome matrix
OUTCOME_TP = "TP"
OUTCOME_FP = "FP"
OUTCOME_FN = "FN"
BG = "__background__"  # unmatched prediction / miss


def confusion_counts(
    pairs: Iterable[Tuple[str, str]],
    *,
    normalize_case: bool = True,
) -> Dict[str, object]:
    """
    pairs: (predicted_label, ground_truth_label)
    Returns row=GT, col=Pred counts — compact nested dict + flat list.
    """
    labels = set()
    matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    n = 0
    correct = 0
    for pred, gt in pairs:
        if normalize_case:
            pred = (pred or "").strip().lower()
            gt = (gt or "").strip().lower()
        labels.add(pred)
        labels.add(gt)
        matrix[gt][pred] += 1
        n += 1
        if pred == gt:
            correct += 1

    ordered = sorted(labels)
    # dense rows for easy JSON consumers (still tiny)
    dense = {gt: {pred: int(matrix[gt].get(pred, 0)) for pred in ordered} for gt in ordered}
    return {
        "labels": ordered,
        "matrix_gt_rows_pred_cols": dense,
        "num_pairs": n,
        "accuracy": (correct / n) if n else 0.0,
        "correct": correct,
    }


def format_ascii_matrix(conf: Dict[str, object], max_label_len: int = 14) -> str:
    """Tiny ASCII table — fine for Markdown/logs, no image files."""
    labels: List[str] = list(conf.get("labels") or [])  # type: ignore[arg-type]
    dense: Dict[str, Dict[str, int]] = conf.get("matrix_gt_rows_pred_cols") or {}  # type: ignore[assignment]
    if not labels:
        return "(empty confusion matrix)"

    def short(s: str) -> str:
        s = s.replace("__", "")
        return (s[: max_label_len - 1] + "…") if len(s) > max_label_len else s

    hdr = ["GT\\Pred"] + [short(l) for l in labels]
    col_w = [max(len(h), 4) for h in hdr]
    for i, gt in enumerate(labels):
        col_w[0] = max(col_w[0], len(short(gt)))
        for j, pred in enumerate(labels):
            col_w[j + 1] = max(col_w[j + 1], len(str(dense.get(gt, {}).get(pred, 0))))

    def fmt_row(cells: List[str]) -> str:
        return " | ".join(c.ljust(col_w[i]) for i, c in enumerate(cells))

    lines = [fmt_row(hdr), "-+-".join("-" * w for w in col_w)]
    for gt in labels:
        row = [short(gt)] + [str(dense.get(gt, {}).get(pred, 0)) for pred in labels]
        lines.append(fmt_row(row))
    lines.append("")
    lines.append(
        f"pairs={conf.get('num_pairs', 0)}  "
        f"accuracy={float(conf.get('accuracy') or 0.0):.3f}"
    )
    return "\n".join(lines)


def detection_outcome_confusion(
    frame_pairs: Sequence[Tuple[Sequence[Det], Sequence[GT]]],
    iou_threshold: float = 0.5,
    class_sensitive: bool = False,
) -> Dict[str, object]:
    """
    Binary-style outcome matrix from IoU matching:
      - matched → TP (counted on diagonal-ish as TP/TP)
      - unmatched pred → FP
      - unmatched gt → FN

    Stored as 3-way labels for a clear ops view (not class taxonomy).
    """
    # Represent as rows=actual outcome bucket via synthetic pairing
    # We use a 1-row summary counts + tiny matrix for display.
    tp = fp = fn = 0
    for preds, gts in frame_pairs:
        # class-insensitive matching for localization outcomes
        m = match_detections(
            preds, gts, iou_threshold=iou_threshold, class_sensitive=class_sensitive
        )
        tp += int(m["tp"])
        fp += int(m["fp"])
        fn += int(m["fn"])

    # Compact 3x3 with unused cells zero — still tiny
    labels = [OUTCOME_TP, OUTCOME_FP, OUTCOME_FN]
    # Interpret: "true condition" vs "system said"
    # Simpler ops table: counts only
    counts = {OUTCOME_TP: tp, OUTCOME_FP: fp, OUTCOME_FN: fn}
    # Matrix form: rows = ground-truth presence, cols = predicted presence
    # GT person vs Pred person / background
    dense = {
        "person": {"person": tp, BG: fn},
        BG: {"person": fp, BG: 0},
    }
    return {
        "kind": "detection_outcome",
        "counts": counts,
        "labels": ["person", BG],
        "matrix_gt_rows_pred_cols": dense,
        "num_pairs": tp + fp + fn,
        "accuracy": (tp / (tp + fp + fn)) if (tp + fp + fn) else 0.0,
        "correct": tp,
        "iou_threshold": iou_threshold,
        "class_sensitive": class_sensitive,
        "note": "person vs background (localization). FP=false alarm, FN=miss.",
    }


def class_confusion_from_matches(
    frame_pairs: Sequence[Tuple[Sequence[Det], Sequence[GT]]],
    iou_threshold: float = 0.5,
) -> Dict[str, object]:
    """
    After IoU match (class-insensitive), compare pred class vs GT class.
    Unmatched preds → (pred_class, background); unmatched GT → (background, gt_class).
    """
    pairs: List[Tuple[str, str]] = []
    for preds, gts in frame_pairs:
        m = match_detections(
            preds, gts, iou_threshold=iou_threshold, class_sensitive=False
        )
        matched_pred = {int(x["pred_index"]) for x in m["matches"]}  # type: ignore[index]
        matched_gt = {int(x["gt_index"]) for x in m["matches"]}  # type: ignore[index]
        for match in m["matches"]:  # type: ignore[union-attr]
            pi = int(match["pred_index"])  # type: ignore[index]
            gi = int(match["gt_index"])  # type: ignore[index]
            pred_cls = preds[pi][2]
            gt_cls = gts[gi][1]
            pairs.append((pred_cls, gt_cls))
        for pi, pred in enumerate(preds):
            if pi not in matched_pred:
                pairs.append((pred[2], BG))
        for gi, gt in enumerate(gts):
            if gi not in matched_gt:
                pairs.append((BG, gt[1]))

    conf = confusion_counts(pairs)
    conf["kind"] = "class_after_iou_match"
    conf["iou_threshold"] = iou_threshold
    conf["note"] = (
        "Rows=GT class, cols=predicted class (incl. __background__). "
        "Match is IoU-based, class-insensitive."
    )
    return conf


def per_class_prf(conf: Dict[str, object]) -> Dict[str, Dict[str, float]]:
    """Precision/recall/F1 per GT label from a class confusion matrix."""
    labels: List[str] = list(conf.get("labels") or [])  # type: ignore[arg-type]
    dense: Dict[str, Dict[str, int]] = conf.get("matrix_gt_rows_pred_cols") or {}  # type: ignore[assignment]
    out: Dict[str, Dict[str, float]] = {}
    for label in labels:
        if label == BG:
            continue
        tp = int(dense.get(label, {}).get(label, 0))
        fp = sum(int(dense.get(gt, {}).get(label, 0)) for gt in labels if gt != label)
        fn = sum(int(dense.get(label, {}).get(pred, 0)) for pred in labels if pred != label)
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * p * r / (p + r)) if (p + r) else 0.0
        out[label] = {"precision": p, "recall": r, "f1": f1, "tp": tp, "fp": fp, "fn": fn}
    return out
