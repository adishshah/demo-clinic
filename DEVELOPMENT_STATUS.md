# DEVELOPMENT STATUS (update after every session)

## Audit findings (initial state)
Backend was **SQLite/SQLAlchemy** and largely functional (not MongoDB as README claimed). Frontend had real pages wired to it.

Fixed this session:
| Issue | Fix |
|---|---|
| `npm/yarn install` failed (Emergent-hosted tarballs) | removed `@emergentbase/*` + their vite imports and lock entries |
| `pip install -r requirements.txt` failed (`emergentintegrations` not on PyPI) | minimal pinned requirements; clean-venv import verified |
| Frontend did not type-check (6 errors incl. missing `inr` export that would break Doctors page) | fixed; `tsc`, `vite build`, `oxlint` (0 errors) pass |
| Chat "menu"/"stop" → HTTP 500 | escape branch fixed + state persisted |
| Seeded booking IDs (5 chars) unusable in chat | seed uses real generator; regex accepts 5-8 |
| Re-confirming cancelled booking onto taken slot → 500; races → 500 | `_commit_slot` turns IntegrityError into 409 |
| "Pending payments" counted cancelled bookings; cancelled could be "paid" | excluded / blocked; payments show "void" |
| Doctor editor silently dropped 2nd shift of a day (data loss) | multi-shift editor + server validation (HH:MM, order, no overlap) |
| No FAQ management, no handoff | added entity, API, admin pages (FAQs, Enquiries + live badge), chatbot wiring |
| Unknown questions were guessed at | stored as enquiries; patient told desk hours honestly |
| No chat reset | Reset button (new session) |
| No tests | 38 backend tests (booking, double-booking, cancel, reschedule, payments, FAQ, handoff, chat, validation) |

## Feature checklist
- [x] A Patient simulator (live backend, quick replies, demo label, reset)
- [x] B Booking (server-side validation, DB-level double-booking guard)
- [x] C Cancellation  [x] D Rescheduling (old slot released/new reserved, conflict → 409)
- [~] E Doctors: add/edit/activate/fee/days/hours/multi-shift **done**; **breaks, one-off unavailable slots, per-doctor appointment duration: NOT done**
- [~] F Dashboard: overview, appointments, patients, doctors, payments, notifications, FAQs, enquiries **done**; **Settings page and a dedicated Availability/schedule calendar view: NOT done**; Overview lacks "upcoming" & "completed" KPI cards (counts exist in API)
- [x] G Payment simulation (demo labels everywhere)
- [~] H Notifications logged for booking/cancel/reschedule/payment/handoff; reminders are *drafted* via preview button only - **no scheduler**
- [x] I FAQ admin CRUD + patient retrieval  [x] J Human handoff
- [~] K Ollama: intent hint exists and falls back safely; **not exercised against a real Ollama here**; no conversational/FAQ-matching LLM use yet
- [ ] Services admin CRUD (services are read-only seeded data; booking `service_id` supported by API)
- [ ] Patient-side payment history view; admin cancel confirmation dialog
- [ ] Frontend component tests

## Last test results
* Backend `pytest` (live server, isolated SQLite): **38 passed**, repeated 4× stable, 0 server tracebacks.
* Frontend: `tsc -b` clean, `vite build` OK, `oxlint` 0 errors/4 warnings; every page module compiles under the dev server; `/api` proxy + login verified with curl.
* **Playwright specs written (`tests/e2e/clinic-demo-journey.spec.ts`, 4 tests) but NOT RUN** - sandbox cannot download Chromium. Selectors unverified: expect small fixes on first run.
* **No visual/responsive browser check has been done.** Do one manual pass at 390px and 1440px before showing a client.

## Known risks / bugs to check
* Booking `fee` snapshot ignores later fee edits (intended); `service_id` can override doctor fee without checking service/doctor match.
* Chat state `misses` counter can reset flows after 3 misses (by design).
* Notifications timestamps in Overview use `created_at.slice(11,16)` (UTC, not IST) - fix with `fmtDateTime`.
* `Home.tsx`, `Login.tsx`, `Patients.tsx`, `Notifications.tsx` were read only skimmed; not audited line by line.

## Exact next steps
1. Run locally per README; run Playwright (`npx playwright install chromium`), fix selector drift.
2. Availability: add `DoctorTimeOff` (doctor_id, date, start?, end?, reason) → subtract in `clinic.slot_map`; admin UI in Doctors dialog; tests (booking blocked, existing bookings listed on conflict).
3. Settings page + `ClinicSettings` table (name, address, phone, hours) replacing constants in `lib/clinic.py` (needed to resell per clinic).
4. Overview KPIs: upcoming/completed; fix UTC timestamp; admin cancel confirm dialog.
5. Reminders: simple in-process scheduler (or cron script) that drafts T-24h reminders idempotently; document limits.
6. Ollama: test with a real model; add FAQ-embedding/LLM-assisted *matching only* behind rule fallback.
7. Rehearse the 10-step demo (README) and polish responsive layouts.
