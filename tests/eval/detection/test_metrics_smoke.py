"""Smoke tests for detection metrics (no ML weights required)."""

from __future__ import annotations

from tests.eval.detection.metrics import (
    iou,
    match_detections,
    mean_average_precision,
    precision_recall_f1,
)


def test_iou_identical():
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0


def test_match_and_f1():
    preds = [([0, 0, 10, 10], 0.9, "person"), ([50, 50, 60, 60], 0.8, "person")]
    gts = [([0, 0, 10, 10], "person"), ([100, 100, 110, 110], "person")]
    m = match_detections(preds, gts, iou_threshold=0.5)
    assert m["tp"] == 1
    assert m["fp"] == 1
    assert m["fn"] == 1
    prf = precision_recall_f1(m["tp"], m["fp"], m["fn"])
    assert 0.0 < prf["f1"] < 1.0


def test_map_runs():
    pairs = [
        (
            [([0, 0, 10, 10], 0.9, "person")],
            [([0, 0, 10, 10], "person")],
        )
    ]
    out = mean_average_precision(pairs, iou_threshold=0.5)
    assert out["mAP"] > 0.0
