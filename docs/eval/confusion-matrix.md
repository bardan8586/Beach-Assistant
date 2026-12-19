# Confusion matrices (free, tiny, built-in)

Added to the evaluation lab — **no new pip packages**, no plot images, no cloud APIs.

## What you get

| Matrix | Meaning | Why it helps |
|--------|---------|--------------|
| **Outcome** | person vs `__background__` | See misses (FN) vs false alarms (FP) at a glance |
| **Class** | GT class vs predicted class after IoU match | See if the fine-tuned model confuses `swimming` / `out of water` / etc. |
| **Per-class P/R/F1** | From the class matrix | Compact JSON for tuning |

Storage: integer counts inside the same eval JSON (~KB). Markdown gets an ASCII table — no PNGs.

## Run

```bash
PYTHONPATH=. python3 tests/eval/runners/run_detection_eval.py \
  --annotations tests/eval/datasets/real_beach/children_ocean_swim/annotations.json \
  --predictions tests/eval/datasets/real_beach/children_ocean_swim/predictions_detection_person_v2.json \
  --conf 0.0 \
  --pretrained-note "v2 + confusion"
```

Use `--conf 0.0` when predictions were already thresholded.

Code: `tests/eval/detection/confusion.py` (stdlib only).
