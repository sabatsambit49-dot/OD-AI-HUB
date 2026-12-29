#!/usr/bin/env bash
# One-time setup of the ODAIHUB Institute Directory as systemd services.
#
#   sudo ./deploy/install.sh            # run from the repo root (e.g. /opt/institute-directory)
#   sudo APP_USER=myuser ./deploy/install.sh
#
# Installs: Python venv + deps, npm deps, frontend production build,
# /etc/odaihub/backend.env, and the systemd units odaihub-backend,
# odaihub-frontend and odaihub.target. Safe to re-run.
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Run as root: sudo $0" >&2; exit 1
fi

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="${APP_USER:-odaihub}"
ENV_DIR=/etc/odaihub
DATA_DIR=/var/lib/odaihub
ENV_FILE="$ENV_DIR/backend.env"
UNIT_DIR=/etc/systemd/system

say() { printf '\n==> %s\n' "$*"; }
need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing '$1'. $2" >&2; exit 1; }; }

say "Checking prerequisites"
need python3 "Install Python 3.11+ (Ubuntu/Debian: apt install python3 python3-venv python3-pip)"
need node    "Install Node.js 18+ (e.g. https://github.com/nodesource/distributions)"
need npm     "Install npm (comes with Node.js)"
need systemctl "This script needs a systemd-based Linux distribution."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || { echo "Python 3.11+ required, found $(python3 -V)" >&2; exit 1; }
python3 -c 'import venv, ensurepip' 2>/dev/null \
  || { echo "python3-venv is missing (Ubuntu/Debian: apt install python3-venv)" >&2; exit 1; }
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
(( NODE_MAJOR >= 18 )) || { echo "Node.js 18+ required, found $(node -v)" >&2; exit 1; }
NODE_BIN="$(command -v node)"

say "Service user: $APP_USER"
if ! id "$APP_USER" >/dev/null 2>&1; then
  useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi
mkdir -p "$APP_DIR/backend/uploads" "$APP_DIR/backend/static/images" "$APP_DIR/database/recycle_bin"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
as_app() { runuser -u "$APP_USER" -- "$@"; }

say "Backend: Python virtualenv + requirements"
as_app python3 -m venv "$APP_DIR/backend/.venv"
as_app "$APP_DIR/backend/.venv/bin/pip" install --quiet --upgrade pip
as_app "$APP_DIR/backend/.venv/bin/pip" install --quiet -r "$APP_DIR/backend/requirements.txt"

say "Frontend: npm install + production build"
( cd "$APP_DIR/frontend" && as_app env HOME="$APP_DIR" npm install --no-audit --no-fund && as_app env HOME="$APP_DIR" npm run build )

say "Database: $DATA_DIR/edutrack.db"
# The live DB lives outside the repo so "git pull" never overwrites real data.
mkdir -p "$DATA_DIR"
if [[ ! -f "$DATA_DIR/edutrack.db" ]]; then
  cp "$APP_DIR/database/edutrack.db" "$DATA_DIR/edutrack.db"
  echo "Seeded $DATA_DIR/edutrack.db from the repo copy."
else
  echo "Keeping existing $DATA_DIR/edutrack.db."
fi
chown -R "$APP_USER:$APP_USER" "$DATA_DIR"
chmod 750 "$DATA_DIR"

say "Environment file: $ENV_FILE"
mkdir -p "$ENV_DIR"
if [[ ! -f "$ENV_FILE" ]]; then
  SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  sed -e "s|@APP_DIR@|$APP_DIR|g" -e "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" \
    "$APP_DIR/deploy/backend.env.example" > "$ENV_FILE"
  echo "Created $ENV_FILE with a random SECRET_KEY."
else
  echo "Keeping existing $ENV_FILE."
fi
chown root:"$APP_USER" "$ENV_FILE"
chmod 640 "$ENV_FILE"

say "Installing systemd units"
for unit in odaihub-backend.service odaihub-frontend.service odaihub.target; do
  sed -e "s|@APP_DIR@|$APP_DIR|g" -e "s|@APP_USER@|$APP_USER|g" -e "s|@NODE@|$NODE_BIN|g" \
    "$APP_DIR/deploy/systemd/$unit" > "$UNIT_DIR/$unit"
done
systemctl daemon-reload
systemctl enable odaihub-backend.service odaihub-frontend.service odaihub.target
systemctl restart odaihub.target

say "Done"
systemctl --no-pager --lines=0 status odaihub-backend odaihub-frontend || true
cat <<MSG

Frontend:  http://<server-ip>:3000
Backend:   http://127.0.0.1:8000/health   (set UVICORN_HOST=0.0.0.0 in $ENV_FILE to expose it)

Start/stop both:   sudo systemctl start|stop|restart odaihub.target
Backend only:      sudo systemctl start|stop|restart|status odaihub-backend
Frontend only:     sudo systemctl start|stop|restart|status odaihub-frontend
Logs:              journalctl -u odaihub-backend -f    /   journalctl -u odaihub-frontend -f
MSG
