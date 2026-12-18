# ClinicFlow by CengenAI

AI-assisted clinic administration demo: a WhatsApp-style patient assistant plus a clinic operations dashboard,
backed by one FastAPI service. It automates **booking, cancellation, rescheduling, doctor availability, fee
questions, payment tracking, reminders drafts, FAQs and human handoff**. It is an *administrative* tool - it does
not give medical advice.

> **Prototype boundaries (read before demoing):** the WhatsApp channel is **simulated**, payments are **simulated**
> ("DEMO ONLY - NO REAL PAYMENT IS PROCESSED"), and notifications are **logged internally, never sent**. All data is fictional.

## Architecture

```
Browser ──/api──► Vite dev proxy ──► FastAPI (:8001) ──► SQLite (SQLAlchemy)
 React 19 + TS (strict)               routers/*  ─► lib/clinic.py  (ALL business rules)
 Tailwind v4, shadcn/ui, TanStack Q                 ▲                ▲
                                          lib/chatbot.py (rules; optional Ollama intent hint)
```

* **One rules engine.** `backend/lib/clinic.py` owns booking validation, double-booking prevention, cancel,
  reschedule, payment state, handoff. The REST API, the dashboard and the chatbot all call it, so the chat can never
  bypass validation. A partial unique index (`uq_active_slot`) is the final guard against races (returns HTTP 409).
* **AI is optional and advisory.** Ollama may only classify an intent label. It never reads or writes appointments.
  If it is absent the rule engine answers everything. No paid or cloud LLM is used anywhere.
* **Database: SQLite** (SQLAlchemy 2). The repo's earlier docs said MongoDB, but the code never used it (a dead
  `lib/db.py` was removed). SQLite needs no server and fits the zero-budget goal; set `DATABASE_URL` to move to Postgres later.

```
backend/   server.py  seed.py  lib/(clinic, chatbot, ollama, database, dates)  models/  routers/  tests/
frontend/  src/pages (Home, PatientChat, admin/*)  src/components/(whatsapp, admin, ui)  src/lib
tests/     Playwright e2e (e2e/clinic-demo-journey.spec.ts)
```

## Prerequisites
Python 3.12+, Node 20+, yarn (or npm). Optional: [Ollama](https://ollama.com) for local AI.

## Run locally
```bash
# 1. backend  (first boot creates + seeds the SQLite DB automatically)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # optional - defaults work
uvicorn server:app --port 8001 --reload

# 2. frontend (new terminal)
cd frontend && yarn install && yarn dev     # http://localhost:3000
```
* Patient simulator: <http://localhost:3000/patient>
* Admin dashboard: <http://localhost:3000/admin> - demo login `admin@novacare.in` / `nova1234`

## Optional local AI (Ollama)
```bash
ollama serve & ollama pull llama3.2:3b     # any small model; or set OLLAMA_MODEL
```
The app auto-detects it (`GET /api/chat/ai-status`, shown on the landing page). Stop Ollama and nothing breaks.

## Demo data
```bash
cd backend && python seed.py --reset   # wipe + reseed (relative to today's date)
```
or press **Reset demo data** in the dashboard sidebar between presentations.

## Tests
```bash
# backend: run the API (ideally on a scratch DB), then in another shell
DATABASE_URL=sqlite:////tmp/test.db uvicorn server:app --port 8001 &
cd backend && pytest                      # live-server tests, -n 2 as configured in pytest.ini
# frontend
cd frontend && yarn typecheck && yarn lint && yarn build
# end-to-end (backend + frontend running)
cd tests && yarn install && npx playwright install chromium && npx playwright test
```

## Environment variables (`backend/.env.example`)
`DATABASE_URL`, `APP_TZ`, `CORS_ORIGINS`, `SECRET_KEY`, `OLLAMA_URL`, `OLLAMA_MODEL`.

## Conventions kept from the original scaffold
Every route lives under `/api`; the frontend calls relative paths via `src/lib/api.ts`; Pydantic models in
`backend/models/schemas.py` are mirrored **by hand** in `frontend/src/lib/types.ts` - change both together.
Use `errorMessage(err)` from `api.ts` to show API errors. Ids are string UUIDs.

## Troubleshooting
* Port 8001 busy / chat says "couldn't reach the clinic server": backend isn't running or `/api` proxy target differs.
* Empty slots: today's past slots are hidden; doctors don't work Sundays. Reseed with `python seed.py --reset`.
* Admin 401 after a restart: sign in again (cookie is signed with `SECRET_KEY`).

## Known limitations
* No external WhatsApp/SMS/payment gateway; reminders are *drafted and logged*, not scheduled or sent.
* Availability = weekly shifts (multiple per day) in 30-minute slots. Breaks / one-off leave, per-doctor slot
  length and a services admin UI are **not built yet** (see `DEVELOPMENT_STATUS.md`).
* Single shared demo admin account; no roles.
* Browser E2E spec is written but was not executed in the build sandbox (no Chromium) - run it locally.

## Going live later (separate paid modules)
WhatsApp Business Cloud API (webhook + approved templates), a real payment gateway (Razorpay/UPI webhooks),
a job scheduler for reminders, per-clinic config/branding, real staff auth with roles, Postgres, HTTPS hosting,
and DPDP-compliant consent/retention for patient data.
