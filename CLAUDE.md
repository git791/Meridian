# CLAUDE.md

This file gives AI coding assistants quick context for working in the Meridian repository.

## Run Commands

- **Full stack (Docker Compose)**:
  `docker compose up --build` (Frontend: `http://localhost:3000`, Backend: `http://localhost:8080`, MailHog: `http://localhost:8025`)
- **Backend (local)**:
  `cd backend && uvicorn main:app --reload --host 0.0.0.0 --port 8080`
- **Frontend (local)**:
  `cd frontend && npm run dev`

## Test & Check Commands

- **Backend tests + coverage** (run from `backend/`):
  `DATABASE_URL=sqlite:///./test.db python -m pytest tests/ -v --cov=. --cov-fail-under=75`
- **Backend lint & typecheck**:
  `ruff check backend/` and `mypy backend/ --ignore-missing-imports`
- **Frontend typecheck & lint**:
  `cd frontend && npx tsc --noEmit && npm run lint`

## Demo vs. Live Mode Switch

- **Backend**: `DEMO_MODE=true` (default in `backend/core/config.py`) uses keyword heuristics for intent parsing, generates synthetic calendar slots, returns sample transcripts/summaries, sends emails via local SMTP (MailHog or `backend/scripts/sink_smtp.py`), and logs Pub/Sub events to stdout. Set `DEMO_MODE=false` with valid `GCP_PROJECT`, Google OAuth tokens, and Gmail/Calendar scopes for live mode.
- **Frontend**: `NEXT_PUBLIC_DEMO_MODE` defaults to demo mode (`!== "false"`), appending `?demo=true` to API calls. Set `NEXT_PUBLIC_DEMO_MODE=false` and `NEXT_PUBLIC_API_URL` when connecting to a live backend.

## Known Gaps & Caveats

- **No hosted public demo**: The repository defaults `NEXT_PUBLIC_API_URL` to `http://localhost:8080`; the earlier Cloud Run deployment is offline.
- **Demo-mode canned AI**: When `DEMO_MODE=true`, audio transcription, meeting summaries, and `/api/v1/summaries` return canned sample data even though `POST /api/v1/audio/upload` accepts real file uploads.
- **Reminder & Pub/Sub in local dev**: The 60-second reminder loop in `backend/main.py` and `publish_event` in `backend/core/pubsub.py` run against local SMTP and stdout logs respectively when `DEMO_MODE=true`.
- **Vertex AI SDK**: Uses `vertexai.generative_models.GenerativeModel` configured via `settings.GEMINI_MODEL` (default `gemini-2.5-flash`).
