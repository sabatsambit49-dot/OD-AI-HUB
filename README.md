# 🎓 ODAIHUB Institute Directory Portal

**A comprehensive educational institution directory and analytics platform** — empowering students, professionals, and institutions across Odisha to discover, explore, and connect with educational opportunities through AI-powered insights.

🌐 **Live Demo (Local):** [http://localhost:3000/](http://localhost:3000/)
⚙️ **Backend API Docs:** [http://localhost:8000/api/docs](http://localhost:8000/api/docs)

---

## OD OS (the full team system)

The [`od-os/`](od-os/) folder holds **OD OS**, the OD AI Hub team system built on top of this portal: work and
projects, marketing, people, learning, internships, finance, and AI agents you can teach your own answers.

- **Backend:** Python, FastAPI, SQLAlchemy, SQLite, Uvicorn
- **Frontend:** React 18, Vite 5, Tailwind CSS
- **AI:** Ollama with `qwen2.5:1.5b`, on your own server
- **Ports:** website 3100, API 8100

Setup and Linux deployment are in [`od-os/README.md`](od-os/README.md). The rest of this page describes the
original Institute Directory Portal.

---

## 🚀 What This Project Does

The **ODAIHUB Institute Directory Portal** is a React + FastAPI full-stack web application that provides:

- **🔍 Institution Search** — Search and filter colleges, universities, and schools across cities and districts.
- **📊 Analytics Dashboard** — Visualise student enrolment trends, seat utilisation, and institutional distribution.
- **📚 Course Matrix** — Explore programmes, branches, and academic years across institutions.
- **🎓 Coaching Directory** — Discover coaching classes and professional training programmes.
- **⚡ Problem Statements** — Browse and submit real-world innovation challenges for students.
- **🏛️ Institution Pages** — Deep-dive into individual institution profiles with departments, branches, and graph data.

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, Vite 5, TailwindCSS 3, Recharts |
| Backend | Python 3.11+, FastAPI, SQLAlchemy, Uvicorn |
| Database | SQLite (included — `database/edutrack.db`) |
| Auth | JWT Bearer Token (HS256) |
| UI Icons | Material Symbols, Lucide React |
| Fonts | Google Fonts (Noto Serif, Inter, Public Sans) |

---

## 📁 Project Structure

```
institute-directory/
├── frontend/              # React + Vite application (Port 3000)
│   ├── src/
│   │   ├── components/    # UI components (common, search, analytics, institutions)
│   │   ├── pages/         # Route pages (HomePage, SearchResultsPage, etc.)
│   │   ├── api/           # API client hooks (axios, auth, hierarchy, etc.)
│   │   └── context/       # AuthContext, BackendHealthContext
│   ├── vite.config.js     # Vite dev server config (proxies /api/v1 → :8000)
│   └── package.json
│
├── backend/               # FastAPI REST API (Port 8000)
│   ├── app/
│   │   ├── routers/       # API route handlers (institutions, courses, users, etc.)
│   │   ├── models/        # SQLAlchemy ORM models
│   │   ├── schemas/       # Pydantic schemas for request/response validation
│   │   ├── crud/          # Database CRUD operations
│   │   ├── services/      # Business logic services (graph data, analytics)
│   │   ├── utils/         # Auth utilities, JWT helpers
│   │   ├── database/      # SQLAlchemy engine and session
│   │   └── config.py      # Settings (DB URL, JWT secret, ports)
│   ├── requirements.txt
│   └── run_backend.py     # Start backend on port 8000
│
├── database/
│   └── edutrack.db        # SQLite database (pre-seeded with sample data)
│
├── deploy/                # Linux server setup (systemd services)
│   ├── install.sh         # One-time install: venv, npm build, env file, services
│   ├── update.sh          # git pull + rebuild + restart
│   ├── backend.env.example
│   └── systemd/           # odaihub-backend, odaihub-frontend, odaihub.target
└── README.md
```

---

## ⚡ Quick Start (Localhost)

### Prerequisites
- **Python 3.11+** (download: https://python.org)
- **Node.js 18+** (download: https://nodejs.org)
- **Git** (download: https://git-scm.com)

### Manual Launch (development)

#### Step 1 — Start Backend API (Port 8000)
```bash
cd backend

# Install Python dependencies (first time only)
pip install -r requirements.txt

# Start the FastAPI server
python run_backend.py
```
> Backend will start at: **http://localhost:8000**
> API Documentation: **http://localhost:8000/api/docs**

#### Step 2 — Start Frontend (Port 3000)
```bash
cd frontend

# Install Node dependencies (first time only)
npm install

# Start the Vite dev server
npm run dev
```
> Frontend will start at: **http://localhost:3000**

---

## 🐧 Linux Server Deployment (systemd)

Runs the backend and frontend as two systemd services you can start and stop independently.

**Requirements:** a systemd Linux distro (Ubuntu 22.04+/Debian 12+), Python 3.11+ with `python3-venv`, Node.js 18+, Git.

```bash
# Ubuntu/Debian prerequisites (Node 18+ may need NodeSource on older releases)
sudo apt update && sudo apt install -y git python3 python3-venv python3-pip nodejs npm

sudo git clone https://github.com/odaihub/institute-directory /opt/institute-directory
cd /opt/institute-directory
sudo ./deploy/install.sh
```

`install.sh` (safe to re-run):
- creates a `odaihub` system user that owns the app (override with `APP_USER=...`)
- creates `backend/.venv` and installs `requirements.txt`
- runs `npm install` + `npm run build` in `frontend/`
- seeds the live DB at `/var/lib/odaihub/edutrack.db` (outside the repo, so `git pull` never touches real data)
- writes `/etc/odaihub/backend.env` with a random `SECRET_KEY`
- installs and enables `odaihub-backend.service`, `odaihub-frontend.service` and `odaihub.target`

| Service | Port | What it runs |
|---|---|---|
| `odaihub-backend` | 8000 (127.0.0.1 by default) | `uvicorn app.main:app` from `backend/.venv` |
| `odaihub-frontend` | 3000 (all interfaces) | `vite preview` of `frontend/dist`, proxying `/api/v1`, `/static`, `/images` to :8000 |

### Start / stop

```bash
sudo systemctl start odaihub.target      # both
sudo systemctl stop odaihub.target       # both
sudo systemctl restart odaihub.target    # both

sudo systemctl start odaihub-backend     # backend only (stop|restart|status)
sudo systemctl start odaihub-frontend    # frontend only (stop|restart|status)

journalctl -u odaihub-backend -f         # live logs
journalctl -u odaihub-frontend -f
```

Both services start on boot. Disable that with `sudo systemctl disable odaihub.target odaihub-backend odaihub-frontend`.

### Updating

```bash
sudo /opt/institute-directory/deploy/update.sh   # git pull, reinstall deps, rebuild frontend, restart
```

### Configuration

Edit `/etc/odaihub/backend.env` (see `deploy/backend.env.example`), then `sudo systemctl restart odaihub-backend`.
To reach the API docs from another machine, set `UVICORN_HOST=0.0.0.0` and open port 8000 in the firewall.
Open port 3000 for the site, e.g. `sudo ufw allow 3000/tcp`. For a public domain with HTTPS, put Nginx/Caddy in front of port 3000.

> **Security:** change the default user passwords below right after the first login on any server reachable from the internet.

---

## 🔑 Default Login Credentials

| Username | Password | Role | Permissions |
|----------|----------|------|-------------|
| `admin` | `admin123` | Admin | Full access — create, edit, delete, manage users |
| `omm` | `admin123` | Admin | Full access |
| `testuser` | `password123` | Editor | Create & edit records |
| `test123` | `password123` | Viewer | Read-only access |

---

## 🌐 Available Pages & Routes

| Route | Page | Description |
|-------|------|-------------|
| `/` | Home | Landing page with ecosystem overview |
| `/search` | Institution Search | Filter and search all institutions |
| `/institution/:id` | Institution Detail | Full profile with graph data |
| `/analytics` | Analytics Dashboard | Enrolment trends and data visualisations |
| `/course-matrix` | Course Matrix | Explore programmes across institutions |
| `/coaching` | Coaching | Coaching centres and training programmes |
| `/problem-statements` | Problem Statements | Innovation challenges |
| `/management` | Management Console | Admin data entry and CRUD console |

---

## 🗄️ Database

The SQLite database (`database/edutrack.db`) is included in this repository and comes **pre-seeded** with sample data:
- Institutions, States, Districts, Institution Types
- Courses, Branches, Academic Years
- Academy Courses, Categories, Pillars
- Website content (Events, Blog Posts, Team Members, etc.)
- User accounts (see credentials above)

> **Note:** The database uses WAL (Write-Ahead Logging) mode for performance. The `.db-shm` and `.db-wal` files are safe to delete — they'll be recreated on next start.

---

## 🔧 Environment Configuration

The backend automatically uses `database/edutrack.db`. To use a custom database path, set the environment variable:

```bash
# Windows
set DATABASE_URL=sqlite:///path/to/your/database.db

# Linux/Mac
export DATABASE_URL=sqlite:///path/to/your/database.db
```

---

## 📦 API Endpoints Overview

| Prefix | Description |
|--------|-------------|
| `/api/v1/auth` | Login, register, get current user |
| `/api/v1/institutions` | List and search institutions |
| `/api/v1/states` | State hierarchy |
| `/api/v1/districts` | City/district listing |
| `/api/v1/courses` | Course catalogue |
| `/api/v1/academic-years` | Academic year data with graph data |
| `/api/v1/admin/*` | Admin-only CRUD (requires auth) |
| `/health` | Backend health check |

Full interactive API docs: **http://localhost:8000/api/docs**

---

## 🙌 Contributing

1. Fork this repository
2. Create your feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'`
4. Push to the branch: `git push origin feature/my-feature`
5. Open a Pull Request

---

## 📄 License

This project is part of the **ODAIHUB** platform — an AI talent-to-innovation ecosystem for Odisha.

© 2026 ODAIHUB Educational Systems. All rights reserved.
