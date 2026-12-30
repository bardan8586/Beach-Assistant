# FiftyOne (optional)

Local visual inspection of ground-truth vs predicted detections.

| Item | Detail |
|------|--------|
| Licence | Apache-2.0 (Voxel51 FiftyOne) |
| Required for production? | **No** |
| Paid API? | **No** — runs locally |

## Install (separate from production)

```bash
# Prefer a dedicated venv so production ai/requirements.txt stays lean
python3 -m venv .venv-fiftyone
source .venv-fiftyone/bin/activate
pip install -r tests/eval/fiftyone/requirements-fiftyone.txt
```

## Import + launch

```bash
python tests/eval/fiftyone/import_dataset.py \
  --annotations tests/eval/datasets/sample_synthetic/annotations.json \
  --predictions tests/eval/datasets/sample_synthetic/predictions_detection.json \
  --name beach_sample_synthetic \
  --overwrite \
  --launch
```

Use this to spot false positives/negatives before trusting numeric mAP.

**Note:** The sample synthetic dataset has no image files; samples use placeholder paths. For real inspection, export frames from CVAT-labelled video and point `filepath` at actual images (extend the importer when you have real_annotated data).
