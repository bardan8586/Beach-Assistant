"""Regression coverage for fresh versus retained Norfair observations."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("norfair")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai"))
from tracker import PersonTracker


BOX = (10, 20, 50, 80, 0.9, "person")


def warm_tracker(max_staleness=1.0):
    tracker = PersonTracker(max_staleness=max_staleness, backend="norfair")
    for frame in range(6):
        tracks = tracker.update([BOX], timestamp=frame * 0.1)
        assert len(tracks) == 1
        assert tracks[0].observed
    return tracker, tracks[0].track_id


def test_missed_frame_preserves_id_but_not_fresh_observation():
    tracker, track_id = warm_tracker()
    tracks = tracker.update([], timestamp=0.6)
    assert len(tracks) == 1
    retained = tracks[0]
    assert retained.track_id == track_id
    assert not retained.observed
    assert retained.last_seen == pytest.approx(0.5)
    assert tracker.last_seen[track_id] == pytest.approx(0.5)


def test_reacquisition_updates_timestamp_without_changing_id():
    tracker, track_id = warm_tracker()
    tracker.update([], timestamp=0.6)
    tracks = tracker.update([BOX], timestamp=0.7)
    assert len(tracks) == 1
    assert tracks[0].track_id == track_id
    assert tracks[0].observed
    assert tracks[0].first_seen == pytest.approx(0.0)
    assert tracks[0].last_seen == pytest.approx(0.7)


def test_retained_track_expires_on_source_time():
    tracker, track_id = warm_tracker(max_staleness=0.2)
    assert tracker.update([], timestamp=0.8) == []
    assert track_id not in tracker.last_seen
    assert track_id not in tracker.first_seen
