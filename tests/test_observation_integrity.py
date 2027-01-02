"""Regression coverage for observed track identity, video time and alert evidence."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai"))
from observation import bbox_center, match_poses, playback_timestamp
from temporal_analyzer import TemporalAnalyzer, SwimmerState
from alert_engine import AlertEngine, AlertLevel, AlertReason


def test_video_time_is_monotonic_and_starts_at_first_frame():
    assert playback_timestamp(0, 0, 25, None) == 0
    assert playback_timestamp(1, 40, 25, 0) == pytest.approx(.04)
    assert playback_timestamp(2, 0, 25, .04) == pytest.approx(.08)
    assert playback_timestamp(3, float("nan"), 25, .08) == pytest.approx(.12)


def test_pose_matching_uses_all_people_and_rejects_ambiguous_evidence():
    a = SimpleNamespace(track_id=1, bbox=(0, 0, 40, 40))
    b = SimpleNamespace(track_id=2, bbox=(60, 0, 100, 40))
    pose = np.array([[70, 10, .9], [80, 20, .9], [90, 30, .9]])
    assert bbox_center(a.bbox) == (20, 20)
    assert bbox_center(b.bbox) == (80, 20)
    assert list(match_poses([pose], [a, b])) == [2]
    overlap = SimpleNamespace(track_id=3, bbox=(65, 0, 95, 40))
    assert match_poses([pose], [a, b, overlap]) == {}
    assert match_poses([pose, pose], [a, b]) == {}


def test_continuous_struggle_and_missing_evidence():
    analyzer = TemporalAnalyzer()
    for i in range(40):
        state, _ = analyzer.update(1, (20, 20), 15, "caution", "swimming_normal", i)
    assert state is SwimmerState.NORMAL
    for i in range(40, 61):
        state, _ = analyzer.update(1, (20, 20), 15, "caution", "struggling", i)
        expected = (SwimmerState.TIRING if i < 50 else
                    SwimmerState.STRUGGLING if i < 60 else SwimmerState.CRITICAL_STRUGGLING)
        assert state is expected
    state, _ = analyzer.update(1, (20, 20), 15, "caution", None, 61)
    assert state is SwimmerState.UNKNOWN
    state, _ = analyzer.update(1, (20, 20), 15, "caution", "struggling", 70)
    assert state is SwimmerState.TIRING
    analyzer.cleanup([])
    assert 1 not in analyzer.last_observed


def _alert(engine, t, score, state="normal", pose=None):
    return engine.update(9, score, "high", state, {"stationary": 40.0},
                         (25, 80), "caution", t, pose)


def test_first_alert_uses_video_clock_and_accepts_factor_mapping():
    engine = AlertEngine()
    for t in range(8):
        assert _alert(engine, t, 75) is None
    alert = _alert(engine, 8, 75)
    assert alert is not None
    assert alert.level == AlertLevel.ALERT
    assert alert.reason == AlertReason.STATIONARY_SUBMERGED
    assert alert.location == (25, 80)
    engine.cleanup([])
    assert engine.get_active_alerts() == [alert]
    assert "outcome unknown" in alert.action_recommended


def test_watch_time_does_not_count_toward_emergency_hysteresis():
    engine = AlertEngine()
    _alert(engine, 0, 55)
    _alert(engine, 2, 55)
    assert _alert(engine, 3, 96, "drowning", "active_drowning") is None
    assert _alert(engine, 5, 96, "drowning", "active_drowning") is None
    alert = _alert(engine, 6, 96, "drowning", "active_drowning")
    assert alert.level == AlertLevel.EMERGENCY
    assert "verification" in alert.action_recommended


def test_norfair_does_not_publish_a_stale_detection_as_fresh():
    pytest.importorskip("norfair")
    from tracker import PersonTracker
    tracker = PersonTracker()
    a = (10, 10, 40, 40, .95)
    b = (80, 10, 110, 40, .95)
    first = tracker.update([a, b], timestamp=0)
    assert len(first) == 2
    ids = {person.bbox: person.track_id for person in first}
    again = tracker.update([a], timestamp=.1)
    assert [person.track_id for person in again] == [ids[a[:4]]]
    assert tracker.last_seen[ids[b[:4]]] == 0
    assert tracker.update([], timestamp=.2) == []
    assert tracker.update([a], timestamp=.3)[0].track_id == ids[a[:4]]


def test_frame_schema_retains_evidence_and_legacy_frames():
    from app.models.frame_result import SwimmerData
    fields = {"track_id": 1, "bbox": {"x": 0, "y": 0, "w": 40, "h": 40},
              "confidence": .8, "risk_score": 15, "risk_level": "LOW",
              "behavior": "NORMAL", "zone": "CAUTION"}
    assert SwimmerData(**fields).evidence is None
    data = SwimmerData(**fields, evidence={"temporal_state": "unknown",
                        "track_age_s": 1, "risk_factors": {"caution_zone": 15},
                        "trajectory": [{"x": 20, "y": 20, "timestamp_ms": 0}]})
    assert data.model_dump()["evidence"]["trajectory"][0]["timestamp_ms"] == 0


def test_temporal_risk_is_not_mislabeled_pose():
    pytest.importorskip("cv2")
    from risk_engine import RiskEngine
    from water_analyzer import WaterZone
    from behavior_analyzer import MotionMetrics, MovementPattern
    motion = MotionMetrics(0, 0, 0, 0, 0, 0, MovementPattern.UNKNOWN)
    score = RiskEngine().calculate_risk(1, WaterZone.CAUTION, motion, 0, 0,
                                      temporal_risk_override=85)
    assert score.factors == {"temporal_signal": 85}


def test_worker_keeps_each_swimmer_trajectory_and_video_clock(monkeypatch, tmp_path):
    """Exercise the real worker with deterministic detector boxes, not real-world accuracy."""
    cv2 = pytest.importorskip("cv2")
    pytest.importorskip("norfair")
    import runpy
    import detector
    import ingest_client
    from app.models.frame_result import FrameResult

    root = Path(__file__).resolve().parents[1]
    clip = tmp_path / "test.mp4"
    writer = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 240))
    assert writer.isOpened()
    for _ in range(6):
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        frame[80:180] = (180, 100, 30)
        frame[180:] = (90, 160, 210)
        writer.write(frame)
    writer.release()
    payloads = []

    class Capture:
        sent = failed = dropped = 0
        def __init__(self, *args, **kwargs):
            pass
        def submit(self, payload):
            payloads.append(FrameResult.model_validate(payload))
        def close(self):
            pass

    monkeypatch.setattr(ingest_client, "AsyncIngestClient", Capture)
    monkeypatch.setattr(detector.Detector, "__init__", lambda self, **kwargs: None)
    monkeypatch.setattr(detector.Detector, "detect_people", lambda self, *args, **kwargs: [
        (30, 110, 60, 150, .95, "person"), (230, 140, 260, 180, .95, "person")
    ])
    for key, value in {"SYSTEM_MODE": "playback", "FRAME_SKIP": "2", "SEND_TO_BACKEND": "true",
                       "SHOW_WINDOW": "false", "ENABLE_POSE": "false", "VIDEO_ID": "synthetic_test"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(sys, "argv", [str(root / "ai/main.py"), str(clip)])
    monkeypatch.chdir(tmp_path)
    runpy.run_path(str(root / "ai/main.py"), run_name="__main__")
    assert [p.frame_index for p in payloads] == [0, 2, 4]
    assert [p.timestamp_ms for p in payloads] == [0, 200, 400]
    for frame in payloads:
        assert 0 <= frame.metrics.latency_ms < 10_000
        assert len(frame.swimmers) == 2
        for swimmer in frame.swimmers:
            trace = swimmer.evidence.trajectory
            assert trace[-1].x == swimmer.bbox.x + swimmer.bbox.w // 2
            assert trace[-1].y == swimmer.bbox.y + swimmer.bbox.h // 2
            assert trace[-1].timestamp_ms == frame.timestamp_ms
