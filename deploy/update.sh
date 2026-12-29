#!/usr/bin/env bash
# Pull latest code, reinstall deps, rebuild the frontend, restart services.
#   sudo ./deploy/update.sh
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run as root: sudo $0" >&2; exit 1; }

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="$(stat -c %U "$APP_DIR")"
as_app() { runuser -u "$APP_USER" -- env HOME="$APP_DIR" "$@"; }

as_app git -C "$APP_DIR" pull --ff-only
as_app mkdir -p "$APP_DIR/backend/uploads" "$APP_DIR/backend/static/images" "$APP_DIR/database/recycle_bin"
as_app "$APP_DIR/backend/.venv/bin/pip" install --quiet -r "$APP_DIR/backend/requirements.txt"
( cd "$APP_DIR/frontend" && as_app npm install --no-audit --no-fund && as_app npm run build )
systemctl restart odaihub.target
systemctl --no-pager --lines=0 status odaihub-backend odaihub-frontend || true
