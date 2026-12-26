# Meridian

A multi-agent meeting scheduler and post-meeting assistant built with FastAPI, Next.js, PostgreSQL, and Google Gemini.

> **Live Demo:** Not currently hosted (the previous Cloud Run deployment is offline, and the frontend defaults to `http://localhost:8080`). You can run the full stack locally in about 2 minutes with `docker compose up --build`.

![Meridian Demo](docs/screenshots/demo.gif)

---

## Screenshots

| Smart Scheduler & Agent Trace | Team Calendar | Meeting Insights |
| :---: | :---: | :---: |
| ![Schedule View](docs/screenshots/schedule.png) | ![Calendar View](docs/screenshots/calendar.png) | ![Summaries View](docs/screenshots/summaries.png) |

---

## What Works Today

| Feature | Status | How It Works in Code |
| :--- | :--- | :--- |
| **Intent parsing & SSE agent trace** | Demo / Real | Uses keyword heuristics when `DEMO_MODE=true`; calls Vertex AI (`gemini-2.5-flash` by default via `GEMINI_MODEL`) when `DEMO_MODE=false`. |
| **Calendar slot search** | Demo / Real | Returns dynamic sample slots in `DEMO_MODE=true`; queries Google Calendar `freebusy` API in live mode. |
| **Slot confirmation & invites** | Real | `POST /api/v1/calendar/confirm` saves the meeting to PostgreSQL/SQLite with the parsed title and attendees, then sends invites (Gmail API in live mode, MailHog SMTP locally). |
| **Audio file upload** | Real (Demo AI) | `POST /api/v1/audio/upload` uploads the `.webm` or audio file to the backend, though `DEMO_MODE=true` still returns canned transcripts and summaries. |
| **Transcription & summaries** | Demo / Real | Returns canned Q3 sample data in `DEMO_MODE=true` (and on `/api/v1/summaries?demo=true`); uses multimodal Gemini in live mode. |
| **24h & 1h email reminders** | Real | Background `asyncio` loop in `backend/main.py` checks confirmed meetings every 60 seconds and sends reminders via Gmail or SMTP. |
| **Google OAuth verification** | Real (Live) | Bypassed in `DEMO_MODE=true`; `backend/api/auth.py` verifies Google access tokens via Google's `tokeninfo` endpoint in live mode. |
| **GCP Pub/Sub events** | Wired (Demo-logged) | `confirm_calendar_slot` calls `publish_event("meeting.confirmed", ...)`, which prints to stdout in demo mode and publishes to Pub/Sub when `GCP_PROJECT` is set in live mode. |
| **Outlook / Slack / Vector search** | Planned | Listed in the roadmap below; not implemented yet. |

---

## Contributors

- **Bibi Sufiya Shariff** (GitHub: [@Suf78](https://github.com/Suf78))
- **Mohammed Ayaan Adil Ahmed** (GitHub: [@git791](https://github.com/git791))

---

## Why We Built This (The Problem and Motivation)

Organizing group meetings usually turns into a messy loop:
1. **Email Ping-Pong**: Going back and forth to find a time when everyone is free.
2. **Calendar Fatigue**: Checking multiple calendars, generating video links, and copying attendee emails by hand.
3. **Forgotten Follow-Ups**: Decisions and action items get lost once the call ends.
4. **Manual Reminders**: Sending "starting in 1 hour" nudges and recap emails takes time away from real work.

### Why a Single LLM Prompt Is Not Enough
Asking one giant prompt to parse dates, query Google Calendar, resolve conflicts, send emails, transcribe audio, and write structured summaries makes the app brittle and hard to debug. Meridian splits the job across specialized agents (orchestration, calendar, email, transcription, and summary) that stream their progress to the UI over Server-Sent Events (SSE).

---

## Core System Architecture

```mermaid
flowchart TD
    User([User in Browser]) -->|Natural Language or Audio| Frontend[Next.js 14 Frontend]
    Frontend -->|POST /api/v1/audio/upload| API[FastAPI Gateway]
    Frontend -->|POST /api/v1/schedule| API
    Frontend -->|POST /api/v1/calendar/confirm| API
    
    subgraph MultiAgentEngine [Multi-Agent Orchestration Engine]
        API --> Orchestrator[Orchestrator Agent - Gemini]
        
        Orchestrator -->|Intent: Schedule or Reschedule| CalAgent[Calendar Agent]
        Orchestrator -->|Intent: Transcribe or Summarise| TransAgent[Transcription Agent]
        TransAgent --> SummaryAgent[Summary Agent]
        SummaryAgent --> EmailAgent[Email Agent]
    end

    subgraph ExternalServices [External Services & Cloud]
        CalAgent <-->|Free/Busy Query & Event Creation| GCal[Google Calendar API v3]
        EmailAgent -->|Live Mode| Gmail[Gmail API v1]
        EmailAgent -->|Local / Demo Mode| MailHog[MailHog SMTP Server]
        TransAgent <-->|Multimodal Audio Processing| VertexGemini[Vertex AI Gemini]
        SummaryAgent <-->|Structured JSON Extraction| VertexGemini
    end

    subgraph DataAndBackground [Persistence & Background Services]
        CalAgent -->|Save Meeting| DB[(PostgreSQL Database)]
        SummaryAgent -->|Save Summaries| DB
        API -->|On Confirm| EmailAgent
        API -->|On Confirm| PubSub[GCP Pub/Sub]
        Daemon[Background Reminder Daemon] -->|Polls every 60s| DB
        Daemon -->|Triggers 24h & 1h Alerts| EmailAgent
    end

    API -.->|Server-Sent Events SSE| Frontend
```

---

## System Layers

Meridian is organized into six layers:

### 1. Presentation Layer (Frontend)
- **Framework**: Next.js 14 (App Router), React 18, TypeScript.
- **Real-Time Streaming**: `streamSchedule` in `frontend/src/lib/api.ts` reads Server-Sent Events from FastAPI and updates the live Agent Activity panel.
- **Audio Capture**: Uses the browser `MediaRecorder` API to record `.webm` audio or attach audio files and upload them to `POST /api/v1/audio/upload`.
- **Views**:
  - **Schedule**: Prompt box, example chips, live agent trace, and interactive slot confirmation cards.
  - **Calendar**: Weekly timetable grid combining sample events with confirmed meetings from the database.
  - **Summaries**: Structured meeting insights showing executive summary, key decisions, topics covered, and action items.

### 2. API and Routing Layer (FastAPI Gateway)
- **Framework**: FastAPI + Uvicorn (`backend/main.py` and `backend/api/routes.py`).
- **Endpoints**:
  - `POST /api/v1/schedule`: Streams multi-agent progress over SSE (`text/event-stream`).
  - `POST /api/v1/audio/upload`: Accepts multipart audio uploads and returns a temporary server file path.
  - `POST /api/v1/calendar/confirm`: Saves the confirmed slot to the database, creates the calendar event, triggers invite emails, and publishes a `meeting.confirmed` event.
  - `GET /api/v1/events`: Returns upcoming events (demo data merged with database records in demo mode, or Google Calendar events in live mode).
  - `GET /api/v1/summaries`: Returns saved summaries (or canned sample summaries in demo mode).
  - `GET /health` and `GET /api/v1/config`: Health check and non-sensitive client config.

### 3. Orchestration Layer
- **File**: `backend/agents/orchestrator.py`
- **Role**: Parses the user request into `IntentSchema` (`schedule`, `reschedule`, `transcribe`, `summarise`, `cancel`, `query`), extracts attendees, duration, preferred time, and meeting title, and routes work to the right agent.
- **Confirmation Gate**: For `schedule`, the orchestrator finds open slots and stops at `awaiting_confirmation` so invites are only sent after the user picks a slot.

### 4. Autonomous Worker Agents
- **Calendar Agent (`backend/agents/calendar_agent.py`)**: Queries Google Calendar `freebusy`, scans in 30-minute steps for up to 3 conflict-free slots, creates events with Google Meet links, and persists `Meeting` rows.
- **Email Agent (`backend/agents/email_agent.py`)**: Sends HTML invites, reminders, cancellations, and personalized action-item summaries via Gmail API (live) or SMTP/MailHog (local/demo).
- **Transcription Agent (`backend/agents/transcription_agent.py`)**: Passes uploaded audio bytes to Vertex AI Gemini for speaker-labeled transcription (or returns `DEMO_TRANSCRIPT` in demo mode).
- **Summary Agent (`backend/agents/summary_agent.py`)**: Extracts decisions, topics, and action items as JSON, stores `MeetingSummary` rows, and emails each attendee their tasks.

### 5. Persistence and Background Layer
- **Database**: PostgreSQL 15 (or SQLite for local tests) via SQLAlchemy 2.0 and Alembic (`backend/models/database.py`).
- **Background Daemon**: `background_reminder_task` in `backend/main.py` wakes up every 60 seconds, checks confirmed meetings starting within 24 hours, and sends 1-day (`1d`) and 1-hour (`1h`) email reminders.

### 6. Cloud and Infrastructure Layer
- **GCP Services**: Vertex AI (`GEMINI_MODEL`, default `gemini-2.5-flash`), Cloud Pub/Sub, Secret Manager, and Cloud Run.
- **Containers & CI/CD**: Dockerfiles for backend and frontend, `docker-compose.yml` for local stack, and `.github/workflows/ci-cd.yml` for Ruff, Mypy, Pytest, and Cloud Run deployment.

---

## Detailed Tech Stack

| Category | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 14, React 18, TypeScript | Interactive dashboard, SSE streaming client, weekly calendar grid |
| **Audio Capture** | Web MediaRecorder API | In-browser `.webm` recording and file upload |
| **Backend** | FastAPI, Uvicorn (Python 3.11+) | Async REST endpoints and Server-Sent Events |
| **AI / LLM** | Google Gemini (`gemini-2.5-flash`) via Vertex AI | Intent parsing, date windowing, audio transcription, summarization |
| **Database & ORM** | PostgreSQL 15, SQLAlchemy 2.0, Alembic | Persistent `meetings` and `meeting_summaries` tables |
| **Validation** | Pydantic v2 & Pydantic-Settings | Strict JSON schemas and typed environment settings |
| **Google APIs** | Google Calendar API v3, Gmail API v1, OAuth2 | Free/busy queries, event creation, email delivery, token verification |
| **Local Mail** | MailHog (or `scripts/sink_smtp.py`) | Local SMTP capture server for testing emails without real inboxes |
| **Messaging** | Google Cloud Pub/Sub | Event publishing on meeting confirmation (`meeting.confirmed`) |
| **DevOps & QA** | Docker, GitHub Actions, Pytest, Ruff, Mypy | Containerization, CI/CD, unit/integration testing, linting, type checking |

---

## How It Works (User Workflow)

```mermaid
sequenceDiagram
    autonumber
    actor User as User
    participant UI as Meridian Frontend
    participant API as FastAPI Backend
    participant Orch as Orchestrator Agent
    participant Cal as Calendar Agent
    participant Email as Email Agent
    participant DB as PostgreSQL DB

    User->>UI: Enters "Schedule a 1-hour sync with alice@test.com next Tuesday"
    UI->>API: POST /api/v1/schedule
    API->>Orch: Parse intent, title & attendees
    Orch-->>UI: SSE: "Parsing your request..."
    Orch->>Cal: Find available slots
    Cal-->>UI: SSE: "Found 2 available slots"
    Orch-->>UI: SSE: "Select a slot to confirm and send invites"
    UI->>User: Displays interactive slot cards

    User->>UI: Clicks "Confirm" on preferred slot
    UI->>API: POST /api/v1/calendar/confirm (with real title & attendees)
    API->>Cal: Create event & save to DB
    Cal->>DB: Insert Meeting row
    API->>Email: Send invite emails to attendees
    API-->>UI: Confirmation response
```

1. **Ask Meridian**: Type a scheduling request or record/attach audio in the Schedule tab.
2. **Watch the Agents**: The Agent Activity panel streams each step in real time over SSE.
3. **Pick a Time**: Choose one of the candidate slots returned by the Calendar Agent.
4. **Confirm with One Click**: Meridian saves the meeting with the parsed title and attendees, then sends out the email invites.
5. **Inspect Calendar & Summaries**: Switch to the Calendar tab to view the weekly grid, or open Summaries to review decisions and action items.

---

## Quickstart: Docker Compose (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/git791/Meridian.git
cd Meridian

# 2. Create your environment file
cp .env.example .env

# 3. Start backend, frontend, PostgreSQL, and MailHog
docker compose up --build
```

Once running:
- **Frontend**: `http://localhost:3000`
- **Backend API & Swagger Docs**: `http://localhost:8080/docs`
- **MailHog Email UI**: `http://localhost:8025`
- **Health Check**: `http://localhost:8080/health`

To stop and remove volumes:
```bash
docker compose down -v
```

---

## Manual Local Setup

### Backend
```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn main:app --reload --host 0.0.0.0 --port 8080
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Visit `http://localhost:3000`.

---

## Configuration and Demo vs. Live Mode

Copy `.env.example` to `.env`:

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `DEMO_MODE` | `true` uses heuristic routing, sample slots, canned summaries, and local SMTP; `false` requires GCP + OAuth | `true` |
| `GEMINI_MODEL` | Vertex AI Gemini model name | `gemini-2.5-flash` |
| `GEMINI_API_KEY` | Gemini API key (optional if using Vertex AI ADC) | `your_gemini_api_key_here` |
| `GCP_PROJECT` | Google Cloud project ID for Vertex AI and Pub/Sub | `your_gcp_project_id` |
| `VERTEX_LOCATION` | Vertex AI region | `us-central1` |
| `DATABASE_URL` | PostgreSQL (or SQLite for tests) connection string | `postgresql://postgres:postgres@localhost:5432/meetings` |
| `NEXT_PUBLIC_API_URL` | Backend base URL used by the Next.js frontend | `http://localhost:8080` |
| `NEXT_PUBLIC_DEMO_MODE` | Set to `false` to stop appending `?demo=true` from the frontend | `true` |
| `SMTP_HOST` / `SMTP_PORT` | Local or external SMTP server | `127.0.0.1` / `1025` |

---

## Testing and Quality Checks

All backend tests run cleanly against an in-memory/local SQLite database without needing live Google Cloud credentials:

```bash
cd backend
DATABASE_URL=sqlite:///./test.db python -m pytest tests/ -v --cov=. --cov-report=term-missing
```

Linting and type checking:
```bash
ruff check backend/
mypy backend/ --ignore-missing-imports
cd frontend && npx tsc --noEmit && npm run lint
```

---

## Repository Structure

```text
Meridian/
├── backend/
│   ├── agents/          # orchestrator, calendar, email, transcription, summary
│   ├── alembic/         # database schema migrations
│   ├── api/             # FastAPI routes and Google OAuth token verification
│   ├── core/            # Pydantic settings and GCP Pub/Sub helper
│   ├── models/          # SQLAlchemy models and Pydantic schemas
│   ├── scripts/         # Local raw SMTP sink for testing without MailHog
│   ├── tests/           # Unit and FastAPI integration tests (17 tests)
│   └── main.py          # App initialization, lifespan, CORS, 60s reminder loop
├── frontend/
│   └── src/
│       ├── app/         # Next.js App Router pages and global CSS
│       ├── components/  # AgentTrace, CalendarView, ChatInput, MeetingSummary
│       └── lib/api.ts   # SSE stream client, audio upload, REST helpers
├── docs/screenshots/    # README screenshots and demo.gif
├── infra/               # Cloud Build and Cloud Run manifests
├── .github/workflows/   # GitHub Actions CI/CD pipeline
├── CLAUDE.md            # Quick reference for AI coding assistants
├── LICENSE              # MIT License
└── docker-compose.yml   # Local multi-container setup
```

---

## Future Roadmap

- [ ] **Multi-Calendar Support**: Microsoft Outlook and Apple iCloud calendar integrations.
- [ ] **Slack & WhatsApp Connectors**: Schedule meetings and receive summaries directly in team chat.
- [ ] **Live Streaming Transcription**: Real-time WebSocket audio captions during calls.
- [ ] **Smart Compromise Negotiation**: Suggest alternative times across time zones when no single slot fits everyone.
- [ ] **Semantic Search on Summaries**: Embed past meeting notes with pgvector so users can query past decisions.

---

## License

This project is licensed under the [MIT License](LICENSE).
