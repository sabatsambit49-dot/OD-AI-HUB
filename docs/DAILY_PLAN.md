# Team Daily Plan: setup and use

Pages: `/daily-plan` (owner, managers, team leads) and `/my-tasks` (everyone in a team).
Design notes: [DAILY_PLAN_ASSESSMENT.md](DAILY_PLAN_ASSESSMENT.md).

## First-time setup (as the admin, under Daily Plan, Team & Roles)

1. Each staff member registers on the site; approve them under **Users** (role `viewer` is enough).
2. **Create role** for each real job role and fill in its profile.
3. **Add member** for each person: account, name, role, access level and daily hours.
4. **Create team**, choose its manager, then set the lead and move members into it.

## Daily use

**Overview** shows all your teams and anything blocked. **Plan**: save a note, add tasks by hand or let the AI draft them.
Nothing reaches the team until you publish. A person's past tasks are under **Team & Roles**, **History**.
At the end of the day use **Close day**, then **Carry over** unfinished work to a later date as new drafts.

## Optional configuration (`backend/.env`, then restart)

| Setting | Effect |
|---|---|
| `GROQ_API_KEY` | Turns on AI drafting. The note, your answers, role profiles, names, hours, open tasks and recent manager edits are sent to Groq |
| `GROQ_MODEL` | Model to use (default `openai/gpt-oss-120b`) |
| `GROQ_TPM`, `GROQ_MAX_TOKENS` | Match your account's per-minute token limit (8000) and the reply budget (3500) |
| `SMTP_HOST`, `SMTP_FROM` (and user, password) | E-mail copies of notices |
| `DAILY_PLAN_SYNC=inbox` | Copies approved tasks to `dp_task_inbox` for another system; it can write `ext_status` and `ext_status_at` (UTC) back |

Other settings and their defaults are in `backend/.env.example`.

## Not built

WhatsApp messages and replies, voice notes, server-sent events (screens refresh every 20 seconds),
an installable phone app, and an adapter for any particular ERP.
