#!/usr/bin/env bash
# After putting new code in the folder:  sudo ./deploy/update.sh
# Backs up the database, reinstalls, rebuilds and restarts.
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run as root: sudo $0" >&2; exit 1; }
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="$(stat -c %U "$APP_DIR")"
as_app() { runuser -u "$APP_USER" -- env HOME="$APP_DIR" "$@"; }

if [[ -f /var/lib/od-os/edutrack.db ]]; then
  python3 - <<'PY'
import datetime, sqlite3
name = f"/var/lib/od-os/edutrack-{datetime.datetime.now():%Y%m%d-%H%M%S}.db"
with sqlite3.connect("/var/lib/od-os/edutrack.db") as src, sqlite3.connect(name) as copy:
    src.backup(copy)
print("Backup:", name)
PY
fi
as_app "$APP_DIR/backend/.venv/bin/pip" install --quiet -r "$APP_DIR/backend/requirements.txt"
( cd "$APP_DIR/frontend" && as_app npm install --no-audit --no-fund && as_app npm run build )
systemctl restart od-os.target
