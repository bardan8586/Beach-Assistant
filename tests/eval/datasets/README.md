# Evaluation datasets

Place labelled ground-truth JSON here (see `../schemas/annotations.schema.json`).

| Folder | `source_type` | Purpose |
|--------|---------------|---------|
| `sample_synthetic/` | `simulated` | Tiny fixture for smoke-testing runners |
| `real_annotated/` (create when ready) | `real_annotated` | Human-labelled beach footage (CVAT export) |

**Rules**

- Always set `source_type` correctly.
- Never mix simulated and real results without labelling them separately.
- Do not claim drowning-rescue accuracy from `simulated` data.
