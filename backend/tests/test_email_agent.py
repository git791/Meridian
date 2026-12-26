import pytest
from unittest.mock import patch, MagicMock
from agents.email_agent import EmailAgent


@pytest.mark.asyncio
async def test_email_agent_demo_mode():
    agent = EmailAgent(demo_mode=True)
    with patch("smtplib.SMTP") as mock_smtp:
        events = []
        async for event in agent.send_invite({"attendees": ["test@test.com"], "meeting_title": "Sync"}):
            events.append(event)
        assert any(e["status"] == "sent" for e in events)
        mock_smtp.return_value.__enter__.return_value.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_email_agent_uses_title_fallback():
    agent = EmailAgent(demo_mode=True)
    with patch("smtplib.SMTP") as mock_smtp:
        events = []
        async for event in agent.send_invite({"attendees": ["a@b.com"], "title": "Design Review"}):
            events.append(event)
        assert any("Design Review" in e.get("message", "") for e in events)
        mock_smtp.return_value.__enter__.return_value.send_message.assert_called_once()


@pytest.mark.asyncio
async def test_email_agent_smtp_failure_reports_error():
    agent = EmailAgent(demo_mode=True)
    with patch("smtplib.SMTP", side_effect=OSError("Connection refused")):
        events = []
        async for event in agent.send_invite({"attendees": ["a@b.com"], "title": "Sync"}):
            events.append(event)
        assert any(e["status"] == "error" for e in events)


@pytest.mark.asyncio
async def test_email_agent_send_reminder_and_summary():
    agent = EmailAgent(demo_mode=True)
    with patch("smtplib.SMTP") as mock_smtp:
        await agent.send_reminder(["a@b.com"], "Standup", "2026-01-01T10:00:00", "1 hour")
        await agent.send_summary(
            "a@b.com",
            {"title": "Standup", "summary_paragraph": "All good."},
            [{"task": "Ship PR", "deadline": "2026-01-02"}],
        )
        assert mock_smtp.return_value.__enter__.return_value.send_message.call_count == 2
