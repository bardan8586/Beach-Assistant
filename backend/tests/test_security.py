"""Security and hardening regression tests for the API.

Run from backend/: python -m pytest tests -q
"""

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.routes import video as video_routes
from app.utils import results_storage


def _frame(video_id="smoke"):
    return {
        "video_id": video_id,
        "camera_id": "test_cam",
        "frame_index": 0,
        "timestamp_ms": 0,
        "video_width": 1280,
        "video_height": 720,
        "swimmers": [],
    }


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(results_storage, "base_dir", tmp_path)
    monkeypatch.setattr(settings, "INGEST_TOKEN", None)
    monkeypatch.setattr(settings, "MAX_CONCURRENT_JOBS", 1)
    monkeypatch.setattr(video_routes, "processing_jobs", {})
    return TestClient(app)


def test_storage_rejects_path_traversal():
    for bad in ("../etc", "a/b", "..", "", "x" * 65, "bad.id"):
        with pytest.raises(ValueError):
            results_storage.get_video_dir(bad)


def test_ingest_rejects_traversal_video_id(client, tmp_path):
    resp = client.post("/api/data/ingest", json=_frame("../../escape"))
    assert resp.status_code == 422
    assert not (tmp_path.parent / "escape").exists()


def test_ingest_open_when_token_unset(client, tmp_path):
    resp = client.post("/api/data/ingest", json=_frame())
    assert resp.status_code == 200
    assert (tmp_path / "smoke" / "results.jsonl").exists()


def test_ingest_requires_token_when_set(client, monkeypatch):
    monkeypatch.setattr(settings, "INGEST_TOKEN", "s3cret")
    assert client.post("/api/data/ingest", json=_frame()).status_code == 401
    assert client.post(
        "/api/data/ingest", json=_frame(), headers={"X-Ingest-Token": "wrong"}
    ).status_code == 401
    assert client.post(
        "/api/data/ingest", json=_frame(), headers={"X-Ingest-Token": "s3cret"}
    ).status_code == 200


def test_upload_rejects_non_video_extension(client, tmp_path):
    resp = client.post(
        "/api/video/upload",
        files={"file": ("evil.html", b"<script>alert(1)</script>", "text/html")},
    )
    assert resp.status_code == 415
    assert list(tmp_path.iterdir()) == []


def test_upload_accepts_video_extension(client):
    resp = client.post(
        "/api/video/upload",
        files={"file": ("clip.MP4", b"\x00" * 1024, "video/mp4")},
    )
    assert resp.status_code == 200
    assert resp.json()["video_id"]


def test_results_rejects_invalid_video_id(client):
    assert client.get("/api/video/bad.id/results").status_code == 400
    assert client.get("/api/video/bad.id/metadata").status_code == 400


def test_process_unknown_video_is_404_not_500(client):
    assert client.post("/api/video/process/does-not-exist").status_code == 404


def test_process_rejects_when_job_slots_full(client, tmp_path):
    class Running:
        def poll(self):
            return None

    video_routes.processing_jobs["other"] = {"process": Running(), "camera_id": "c"}
    (tmp_path / "vid1").mkdir()
    (tmp_path / "vid1" / "video.mp4").write_bytes(b"\x00")

    resp = client.post("/api/video/process/vid1")
    assert resp.status_code == 429


def test_production_requires_ingest_token(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "INGEST_TOKEN", None)
    with pytest.raises(RuntimeError, match="INGEST_TOKEN"):
        with TestClient(app):
            pass
