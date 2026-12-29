# OD OS — OD AI Hub Operating System

The full team system, built on top of the Institute Directory Portal. Everything the portal did still works;
this folder is a separate copy, so the original project is not affected.

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python, FastAPI, served by Uvicorn |
| Database | SQLite through SQLAlchemy; new tables and columns are added when the API starts |
| Sign-in | JWT tokens, passwords hashed with bcrypt, optional two-step sign-in |
| AI | Ollama on the same server, model `qwen2.5:1.5b` (see `deploy-ai/README.md`) |
| Frontend | React 18, Vite 5, Tailwind CSS |

## Run it on this computer

Backend (port 8100), from `od-os/backend`:

    pip install -r requirements.txt
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8100

Website (port 3100), from `od-os/frontend`:

    npm install
    npm run dev

Then open http://localhost:3100.

`database/edutrack.db` is this folder's own copy of the data and is not committed to git (see `.gitignore`).
To move to another computer, copy that file too. Uploaded documents are kept in `backend/private_files`
(or the folder named by `OD_FILES_DIR`); back it up with the database. The new tables are created on start.

## What is in it

| Area | Contents |
| --- | --- |
| Dashboard | My tasks, approvals waiting, announcements, meetings, check in / out |
| Work | My Work (tasks, bugs, teams, roles), Projects (Kanban, list, milestones, sprints), Calendar, Approvals, Attendance |
| Marketing | Marketing Studio (brands, campaigns, calendar, review and approval), Resources and prompt builder |
| Workspace | Announcements, meetings, documents, requests |
| People | Employee profiles, leave, holidays, reviews, goals, onboarding |
| Learning | Courses, batches, students, assignments, grades, certificates |
| Internships | Applications, interns, mentors, evaluation |
| Finance | Expenses, revenue, fees, vendors, subscriptions, budgets |
| College directory | The existing institution search, course matrix, analytics, coaching, problem statements, management console |
| System | Reports with CSV export, users, audit log, search |

Who sees what is set by the roles in **My Work → People & Roles**.

Modules are described in `backend/app/services/od_modules.py`; add a field or a module there.

**Home page.** Signed-in staff see one card for each section (Dashboard, OD Intelligence, Work, Marketing,
Workspace, People, Learning, Internships, Finance, College directory, System). A card opens that section's pages.

## Added after the feature review

| Area | What it does |
| --- | --- |
| Accounts | Invitations, invite-only sign-up, password reset and email confirmation links, two-step sign-in (**Account security**) |
| Access | Temporary roles and one-person permission exceptions (**System → Access**) |
| Documents | Earlier versions, share with selected people or a class, Ciinzo documents flagged after a new product release |
| Learning portal | A student sees their classes, material, assignments and grades, submits work and asks questions |
| Team | Chat with private channels, @mentions and read receipts; due and overdue reminders; Monday summaries for managers |
| Connections | GitHub pull requests (read, check results, comment), social figures typed in or imported from CSV |
| AI actions | Assign tasks, add a blog draft, post to a class, send an email, record a decision. Each needs your confirmation |

## How the AI answers are checked

Daily and weekly reports, project progress, task assignments and the weekly focus are calculated from OD OS
records, not written by the model. Other answers are checked for details you didn't give, length and layout,
with a note on the answer. A person still has to read it before using it.

## Switch on email and GitHub

Both are off until you add your own settings (see `deploy/backend.env.example`): `SMTP_*` and `OD_PUBLIC_URL`
for email, `GITHUB_TOKEN` and `GITHUB_REPOS` for GitHub. Without email, the administrator copies invitation and
reset links from **System → Access**.

## Training your own assistant

**OD Intelligence → Training** (administrator, or anyone given "Teach the assistant its answers"). Type a
question, other ways of asking it, and the answer. The **OD Assistant (trained by us)** starts empty and says only
what was taught; questions it can't answer are listed there, without names, for you to teach. General AI and the
other question-answering agents give a taught answer too when the question matches. Answers can be imported from a
CSV with the columns `question,answer` (optional `other_ways` separated by `|`, and `agent`).

**Questions nobody has taught** (from the trained assistant, General AI and the other question-answering agents)
appear on the Training page without names. When you teach the answer, the people who asked get an alert.

**Documents and tasks.** In the trained assistant, **Attach PDF** (also Word or text, up to 10 MB) and ask about it, or
pick a task you taught ("A task to do on a PDF"). Page and word counts, dates, emails, phone numbers and amounts are
read from the file itself. The rest is written by the small model, which reads about the first 19,000 characters, so
check it. Scanned pages have no text and can't be read. Sums, percentages and today's date are calculated.

This stores answers in the database and looks them up. It does not retrain the model's weights.

## Linux Server Deployment (systemd)

The API and the website run as two services, grouped as `od-os.target`.

    # Ubuntu/Debian prerequisites (Node 18+ may need NodeSource on older releases)
    sudo apt update
    sudo apt install -y git python3 python3-venv python3-pip nodejs npm

    # copy this od-os folder to the server, for example to /opt/od-os, then
    cd /opt/od-os
    sudo ./deploy/install.sh

The website is on port 3100. The API listens only on the server itself (port 8100). The database, uploads and
documents are in `/var/lib/od-os`. To bring your current data, copy `database/edutrack.db` with the folder
before installing. An existing server database is never overwritten.

### Start / stop

    sudo systemctl start od-os.target
    sudo systemctl stop od-os.target
    sudo systemctl restart od-os.target
    sudo systemctl status od-os-backend od-os-web
    journalctl -u od-os-backend -f

### Updating

Put the new code in the folder (`git pull` if it is a clone), then:

    sudo ./deploy/update.sh

It backs up the database, reinstalls, rebuilds and restarts.

### Configuration

Settings are in `/etc/od-os/backend.env` (see `deploy/backend.env.example`). The administrator password created
at install time is there too: `sudo grep ADMIN_PASSWORD /etc/od-os/backend.env`. After editing, run
`sudo systemctl restart od-os.target`.

Put HTTPS (for example nginx or Caddy) in front of port 3100 before using it over the internet. For the AI
agents see `deploy-ai/README.md`.

## Phones

The same address works on phones. Below 640 px wide the layout changes by itself: a bottom bar, tables shown as
cards, dialogs from the bottom and folded-away forms.

## Not built yet

- Live web and literature search for the AI agents
- Image generation or design file export
- Posting directly to social accounts and pulling their statistics automatically
- A chat assistant that students talk to (they send questions to staff instead)
