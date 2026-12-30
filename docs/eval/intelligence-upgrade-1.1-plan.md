# Beach Assistant — Intelligence Upgrade 1.1: Real-World Validation

**Principle:** Do not make the AI more complicated until we know exactly where it fails. Credibility over demo impressiveness.

**Production baseline (unchanged until measured wins):** YOLOv8 + Norfair `PersonTracker`.  
**Out of scope until Priority 5:** YOLO26 swap, ByteTrack activation, new paid APIs, architecture rewrite.

## Priorities

| # | Goal | Done when | Status |
|---|------|-----------|--------|
| 1 | Backend + dashboard live video playback E2E | Upload → process → results (and UI where practical) on a known clip | **API E2E PASS** 2026-12-06 — see `intelligence-upgrade-1.1-e2e-notes.md`. Dashboard loads; manual drag-upload recommended once. |
| 2 | Small diverse beach footage set | 5–10 real clips covering diversity axes; inventory updated | **Done (stock)** — 10 free Pexels/Mixkit clips in `tests/data/real_beach/` curated for coastal-monitor value (not random empty scenery). See `footage_inventory.md`. |
| 3 | Manual annotation | Boxes + stable GT IDs + visibility + in_water; safety events only with evidence | **P0 done (proposal-aided)** on 3 stock clips + earlier `new.mp4` pilot. Not CVAT-grade. |
| 4 | Evaluate vs annotations | Detection / simplified tracking / risk runners on real data; baselines in `docs/eval/baseline.md` | **P0 scored** — see `p0-real-beach-baseline.md` (high P, low R on crowds). |
| 5 | Only then A/B | YOLO26n and/or ByteTrack vs baseline on the **same** real set — switch only on evidence | **Still blocked** — fix/understand recall before swapping models |

## Non-negotiables (carry forward from 1.0)

- Preserve uncommitted work; no destructive git cleanup.
- Do not modify `best.pt`.
- Do not auto-download large models.
- Synthetic metrics ≠ real-world proof.
- Beach Assistant remains a research / decision-support prototype — not autonomous rescue.

## Relation to 1.0

Upgrade 1.0 built the evaluation lab and stabilized Norfair deps.  
Upgrade 1.1 **feeds that lab with real annotated beach data** and closes the E2E validation gap.
