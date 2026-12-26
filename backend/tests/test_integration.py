import json
from unittest.mock import patch
from fastapi.testclient import TestClient
from main import app


client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "demo_mode" in data


def test_public_config_endpoint():
    resp = client.get("/api/v1/config")
    assert resp.status_code == 200
    data = resp.json()
    assert "demo_mode" in data


def test_schedule_sse_demo_flow():
    resp = client.post(
        "/api/v1/schedule?demo=true",
        json={"message": "Schedule a sync with alice@test.com tomorrow"},
    )
    assert resp.status_code == 200
    lines = [l for l in resp.text.splitlines() if l.startswith("data: ")]
    events = [json.loads(l.replace("data: ", "")) for l in lines]
    agents = [e.get("agent") for e in events]
    assert "orchestrator" in agents
    assert "calendar_agent" in agents
    assert "email_agent" not in agents
    assert agents[-1] == "done"


def test_confirm_calendar_slot_demo():
    with patch("smtplib.SMTP"):
        resp = client.post(
            "/api/v1/calendar/confirm?demo=true",
            json={
                "slot": {"start": "2026-12-27T10:00:00Z", "end": "2026-12-27T11:00:00Z"},
                "title": "Architecture Review",
                "attendees": ["alice@test.com", "bob@test.com"],
            },
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"


def test_events_and_summaries_demo():
    events_resp = client.get("/api/v1/events?demo=true")
    assert events_resp.status_code == 200
    assert isinstance(events_resp.json(), list)

    summaries_resp = client.get("/api/v1/summaries?demo=true")
    assert summaries_resp.status_code == 200
    assert isinstance(summaries_resp.json(), list)
    assert len(summaries_resp.json()) >= 1


def test_audio_upload_endpoint():
    resp = client.post(
        "/api/v1/audio/upload",
        files={"file": ("meeting.webm", b"fake-audio-bytes", "audio/webm")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "file_path" in data
    assert data["filename"] == "meeting.webm"
    assert data["bytes"] == len(b"fake-audio-bytes")


def test_live_mode_rejects_missing_token():
    from core.config import settings
    orig = settings.DEMO_MODE
    try:
        settings.DEMO_MODE = False
        resp = client.get("/api/v1/events?demo=false")
        assert resp.status_code == 401
    finally:
        settings.DEMO_MODE = orig
