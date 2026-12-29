# Team Daily Plan Dashboard: assessment of the current codebase

Checked on 2026-12-29 against the 7-page architecture PDF.

## What exists and will be reused

| Need | What OD AI HUB has | Use |
|---|---|---|
| Login | JWT with revocable sessions; accounts approved by an admin; global roles `admin`, `editor`, `viewer` | Reused as is. Team members are ordinary approved accounts |
| API | One FastAPI app under `/api/v1` | New routes under `/api/v1/daily-plan` |
| Database | SQLite through SQLAlchemy (`database/edutrack.db`), additive startup migration | Same database, new `dp_` tables only |
| Audit | `audit_logs` table and `record_audit_log()` | Reused |
| AI | Gemini client (`services/gemini_service.py`) used by CSV import | Reused for the planner |
| Web app | React, Vite, Tailwind, shared modal, form and table helpers | Reused |

## What is missing

- People with a team, job role and daily capacity. `users` holds logins only. `team_members` is public "Our Team" website content, not a staff roster.
- Job roles, role profiles, teams, daily plans, tasks, task events.
- Any task or agent backend. The PDF mentions an existing run engine with a job queue; this project has none.
- Any notification channel: no email, SMS, push or WhatsApp code.
- Any external ERP or task system.
- A Gemini key: there is no `backend/.env`, so AI drafting needs `GEMINI_API_KEY` to be set.

## Where this build differs from the PDF, and why

| PDF | Built as | Reason |
|---|---|---|
| Next.js | Existing React and Vite app | One front end, one login |
| PostgreSQL with row-level security | SQLite, with team scoping enforced in one server module | Existing database; SQLite has no row-level security |
| Claude through the Anthropic SDK | Existing Gemini client | Existing AI setup; the planner is one module if you want to change it |
| Server-sent events | The screens refresh every 20 seconds | The browser's event stream cannot send the login header, and a token in the URL would leak into logs |
| ERP adapter (API, then views) | Adapter that reads accounts read-only; optional task inbox table, off by default | There is no external system to call, and no endpoints are invented |
| WhatsApp and email | In-app notices; email only once SMTP is configured; no WhatsApp | WhatsApp needs a Business account and approved templates |

## Who sees what

| | Owner (`admin`) | Manager | Team lead | Member |
|---|---|---|---|---|
| Notes and approval | All teams | Own teams | Own team, if allowed | No |
| Progress | All | Own teams | Own team | Own tasks |
| Update task status | Yes | Own teams | Own team | Own tasks |
| Role profiles | All | Own roles | Suggest | No |
| Sync settings | Yes | No | No | No |

## Data model

The PDF's ten tables: `dp_people`, `dp_roles`, `dp_role_profiles`, `dp_teams`, `dp_manager_notes`, `dp_plans`, `dp_tasks`, `dp_task_events` (append-only), `dp_agent_runs`, `dp_external_links`.

Added for reliability: `dp_jobs` (retry queue), `dp_notifications`, `dp_task_inbox`.

No existing table is altered.
