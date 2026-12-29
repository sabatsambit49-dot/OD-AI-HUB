# Team Daily Plan: implementation report (2026-12-29)

## Groq migration (2026-12-29)

The Daily Plan AI now uses Groq (`https://api.groq.com/openai/v1`, chat completions) with
`openai/gpt-oss-120b`. The database, permissions and approval rule are unchanged. Gemini is still used by one
other feature, "Use Gemini AI" in the CSV import, which was not part of this change.

| File | Change |
|---|---|
| `backend/app/services/ai_provider.py` | New. The interface the planner uses, so the provider can be swapped |
| `backend/app/services/groq_service.py` | New. Request, structured output, timeouts, retries, error messages |
| `backend/app/services/daily_plan/planner.py` | Uses the provider; no database lock during the AI call; duplicate and draft protection |
| `backend/app/config.py`, `backend/.env.example` | `GROQ_*` settings |
| `backend/app/routers/daily_plan.py`, `SetupTab.jsx`, `PlanTab.jsx`, `docs/DAILY_PLAN.md` | Groq wording; new Redraft control |
| `backend/tests/` | `test_groq_planner.py` added; tests never call the real service |

**Configuration** (`backend/.env`, ignored by git and excluded from the build; restart the backend after editing):
`GROQ_API_KEY` and `GROQ_MODEL`. Optional: `GROQ_TPM` (8000), `GROQ_MAX_TOKENS` (3500), `GROQ_TIMEOUT` (60),
`GROQ_REASONING_EFFORT` (low). The key is sent only in the request header. A search of the frontend, backend
source, docs, build output and test logs found it only in `backend/.env`.

**Model check:** the account lists `openai/gpt-oss-120b` as active. It supports strict JSON-schema output, which
is used. Other models get best-effort schema or plain JSON mode; only the default model was tested for real.

**Account limits seen:** 100 requests a day and 8,000 tokens a minute. A 10-person team fitted in one request.
Large teams are trimmed (old edits first, then open-task lists); if still too big, draft for fewer people.

### Real Groq results (no model replaced, made-up team members)

| Check | Result |
|---|---|
| Planning and approval script, final code | 19 passed, 1 failed (see below) |
| Browser: instruction, edit, redraft, approve, employee's My Tasks (7 checks and 15 setup steps), final code | 22 passed |
| Rename and delete drafts, then redraft twice | 3 passed |
| Wrong key, wrong model, reply too small, oversized request | each gave a clear message |
| Rate limit (real HTTP 429) | waited about 17 s, retried, succeeded |
| 10-person team | 10 tasks, everyone covered |

The failure: the note mentioned an announcement about admission dates without giving them, and the AI did not
ask. Across four full runs of this script it asked in only one (one of two since the last prompt change). The manager should not rely on it to catch every
missing fact. Malformed and incomplete replies and timeouts cannot be provoked from Groq, so those were tested
with a replaced network call in the automated tests.

### Other checks

Backend tests 72 passed, 0 failed, 0 skipped. Frontend production build passed. Browser manual workflow with no
API key: 55 passed (run before the Redraft control and the duplicate fix, which only act when AI is configured).
The layout and other-module browser suites below were not rerun.

### Problems found and fixed during the migration

- A redraft brought back a task the manager had renamed, so the employee got it twice. Renamed and removed
  drafts are now listed to the AI and refused if returned.
- There was no way to redraft when the AI had no questions. A "Changes for the AI" box with Redraft was added.
- An incomplete reply could delete the earlier drafts. A failed, empty or wholly refused redraft now keeps them.
- The database stayed locked while waiting for the AI.

### Limits

- A differently worded near-duplicate can still appear (for example "find missing courses" beside a task that
  already includes it). Check drafts before approving.
- Draft wording, priorities and questions vary from run to run.
- A redraft sees only your latest answers or changes, not earlier ones.
- The note, role profiles, names, hours, open tasks and recent manager edits are sent to Groq.

---

The sections below describe the earlier end-to-end run, made when the planner still used Gemini.

## Files

**New, backend** (`backend/app/`): `models/daily_plan.py`, `schemas/daily_plan.py`, `routers/daily_plan.py`,
`services/daily_plan/` (`access`, `clock`, `plans`, `metrics`, `planner`, `sync`, `notify`, `worker`),
and `backend/tests/test_daily_plan.py`.

**New, frontend** (`frontend/src/`): `api/dailyPlanApi.js`, `pages/DailyPlanPage.jsx`, `pages/MyTasksPage.jsx`,
`components/dailyPlan/` (`common`, `OverviewTab`, `PlanTab`, `TaskForm`, `TaskHistory`, `ProgressTab`,
`TeamTab`, `SetupTab`, `Notifications`).

**Existing files changed:**

| File | Change |
|---|---|
| `backend/app/main.py` | Registers the routes, the append-only guard and the background worker |
| `backend/app/models/__init__.py` | Registers the new models |
| `backend/app/config.py`, `backend/.env.example` | New optional settings |
| `backend/app/utils/auth_utils.py` | A session must belong to the user named in the token |
| `backend/app/services/gemini_service.py` | An unreadable reply from Gemini is reported as an error, not a crash |
| `backend/tests/conftest.py` | Turns the worker off in tests |
| `frontend/src/App.jsx` | Routes `/daily-plan` and `/my-tasks` |
| `frontend/src/components/common/Navbar.jsx` | Menu link for team members; tighter header for them, menu button below 1024 px |

## Tables, endpoints and tests by phase

All endpoints are under `/api/v1/daily-plan`. No existing table was altered.

### Phase 1: plan and track
Tables: `dp_roles`, `dp_role_profiles`, `dp_teams`, `dp_people`, `dp_manager_notes`, `dp_plans`, `dp_tasks`, `dp_task_events`.

Endpoints: `GET /me`, `GET|POST /roles`, `PATCH /roles/{id}`, `PUT /roles/{id}/profile`, `POST /roles/{id}/suggest`,
`GET /accounts`, `GET|POST /teams`, `PATCH /teams/{id}`, `GET|POST /people`, `PATCH /people/{id}`,
`GET /people/{id}/tasks`, `GET /plan`, `POST /notes`, `POST /tasks`, `PATCH|DELETE /tasks/{id}`,
`POST /plans/{id}/publish`, `POST /plans/{id}/close`, `POST /plans/{id}/carry-over`, `GET /my/tasks`,
`GET|POST /tasks/{id}/events`, `GET /progress`, `GET /overview`.

### Phase 2: AI drafting
Table: `dp_agent_runs`. Endpoints: `POST /draft`, `POST /notes/{id}/redraft`, `GET /runs/{id}`.

### Phase 3: sync and notifications
Tables: `dp_jobs`, `dp_notifications`, `dp_task_inbox`, `dp_external_links`.
Endpoints: `GET /notifications`, `POST /notifications/read`, `POST /teams/{id}/announce`,
`GET /integration`, `POST /integration/run`.

### Phase 4: trends and daily reports
No new tables. Endpoint: `GET /trends`. The daily roll-up is part of `GET /plan` and closing a day;
the evening recap is a notification; past manager edits are given to the planner as examples.

## End-to-end test run (2026-12-29)

All testing ran on copies of the database, with separate servers (API 8011, web 3011, e-mail capture 8025,
model stand-in 8026). The live database was not written to: its row counts and latest institution change were
identical before and after.

### Startup

Backend and frontend started without errors; health check, API through the web proxy, database reads and
sign-in all worked. After installing the fixes, the live app answered on 8000 and 3000.

### Results (final runs)

| Suite | Passed | Failed | Skipped |
|---|---|---|---|
| Backend tests (`pytest`, includes the older modules' tests) | 51 | 0 | 0 |
| Security, API, duplicates, records, e-mail (scripted against the API) | 56 | 0 | 0 |
| Browser: full working day (admin, manager, lead, employee, outsider) | 55 | 0 | 0 |
| Browser: AI drafting with a stand-in model (14 AI checks and the 15 setup steps) | 29 | 0 | 0 |
| Browser: other OD AI HUB modules | 39 | 0 | 0 |
| Layout: 18 screens and dialogs at 1920, 1366, 768 and 375 px, plus 2 long-text checks | 74 | 0 | 0 |
| Frontend production build | passed | | |
| Frontend unit tests and lint | none exist in the project | | not run |
| Real Gemini | | | not run |

The browser suites used the real forms, buttons, dropdowns and navigation, driven by script in the built-in browser.

**Workflows covered:** sign-up, approval, wrong password, team and role setup, members, capacity, notes, create,
edit, move and delete tasks, over-capacity warning, approval, team update, status changes, comments, blockers,
task history, My Tasks views, overview, progress, trends, close day, roll-up, carry-over, notices, reminders.

**Security:** anonymous calls, forged and logged-out tokens, cross-team and cross-role access, unpublished
drafts, input limits, markup and SQL text, mail-header injection, simultaneous duplicate requests.

**Database:** task history cannot be changed or deleted, published tasks keep history when deleted, deleting a
login keeps task history, foreign keys and integrity check clean.

**E-mail:** delivery was checked against a local capture server only, including by the background worker.

**Other modules:** 18 public pages, an institution page, admin pages hidden from visitors, the Users page, all
13 Management Console tabs load, institution search, and adding an institution then finding it on public search.
Editing and deleting on every console tab, CSV import, PDF upload and password reset were not clicked through.

### Real Gemini integration: not tested (since replaced by Groq)

No `GEMINI_API_KEY` is configured. The stand-in model checked the app's handling of drafts, questions, redraft,
approval, a rejected key, rate limit, server error and unreadable or wrongly shaped replies. It says nothing about
the quality of Gemini's drafts or whether a live request is accepted.

### Bugs found and fixed (each rerun after the fix)

| # | Problem | Fix |
|---|---|---|
| 1 | Approving one task asked about another person's overload | Only the people being published are checked |
| 2 | Simultaneous saves of the same team, role or carried task gave a server error | Clear "already saved" message; no duplicate was ever stored |
| 3 | A line break in a task title stopped its e-mail from sending | Subject is put on one line |
| 4 | A non-JSON reply from Gemini gave a server error | Reported as an unreadable answer |
| 5 | A wrongly shaped draft gave a server error | Reported as an unexpected shape |
| 6 | A failed redraft hid the manager's open questions | The last good run stays visible |
| 7 | A very long word pushed the phone screen and dialogs sideways | Long words wrap |

Other failures during the runs were mistakes in the test script (wrong labels, order or paths); they were corrected
and the suites rerun.

## Remaining issues and limits

- On a phone, the Team & Roles tables scroll sideways inside their box.
- The build warns that the JavaScript bundle is large.
- E-mail has not been tried with a real mail provider, including its encryption and sign-in.
- WhatsApp, voice notes, live streaming updates, an installable phone app and an ERP adapter are not built.
- A team's manager and lead are checked by the application, not by a database foreign key.
  Teams and people are deactivated, never deleted.

## Configuration needed

| Item | Needed for |
|---|---|
| `GROQ_API_KEY` in `backend/.env` | AI drafting (set) |
| `SECRET_KEY` in `backend/.env` | Safe logins; the local default is visible in the source code |
| A new admin password | The default one still works |
| `SMTP_HOST`, `SMTP_FROM` (optional) | E-mail notices |
