#!/usr/bin/env bash
# One-time setup of OD OS as systemd services (Ubuntu/Debian). Safe to run again.
#   sudo ./deploy/install.sh        # from the od-os folder
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Run as root: sudo $0" >&2; exit 1; }

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="${APP_USER:-odos}"
DATA_DIR=/var/lib/od-os
ENV_FILE=/etc/od-os/backend.env

for tool in python3 node npm systemctl; do
  command -v "$tool" >/dev/null || { echo "Missing '$tool'." >&2; exit 1; }
done
python3 -c 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 11))' || { echo "Need Python 3.11+ with python3-venv." >&2; exit 1; }
(( $(node -p 'process.versions.node.split(".")[0]') >= 18 )) || { echo "Need Node.js 18+." >&2; exit 1; }

id "$APP_USER" >/dev/null 2>&1 || useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
mkdir -p "$APP_DIR/backend/uploads" "$APP_DIR/backend/static/images"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
as_app() { runuser -u "$APP_USER" -- env HOME="$APP_DIR" "$@"; }

as_app python3 -m venv "$APP_DIR/backend/.venv"
as_app "$APP_DIR/backend/.venv/bin/pip" install --quiet -r "$APP_DIR/backend/requirements.txt"
( cd "$APP_DIR/frontend" && as_app npm install --no-audit --no-fund && as_app npm run build )

mkdir -p "$DATA_DIR/files" "$DATA_DIR/uploads" "$DATA_DIR/recycle_bin" /etc/od-os
# The live database stays outside the code folder. An existing one is never overwritten.
if [[ ! -f "$DATA_DIR/edutrack.db" && -f "$APP_DIR/database/edutrack.db" ]]; then
  cp "$APP_DIR/database/edutrack.db" "$DATA_DIR/edutrack.db"
fi
chown -R "$APP_USER:$APP_USER" "$DATA_DIR"
chmod 750 "$DATA_DIR"

if [[ ! -f "$ENV_FILE" ]]; then
  SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
  ADMIN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(12))')"
  sed -e "s|^SECRET_KEY=.*|SECRET_KEY=$SECRET|" -e "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$ADMIN|" \
    "$APP_DIR/deploy/backend.env.example" > "$ENV_FILE"
  echo "Created $ENV_FILE. Set OD_PUBLIC_URL in it."
fi
chown root:"$APP_USER" "$ENV_FILE"
chmod 640 "$ENV_FILE"

for unit in od-os-backend.service od-os-web.service od-os.target; do
  sed -e "s|@APP_DIR@|$APP_DIR|g" -e "s|@APP_USER@|$APP_USER|g" -e "s|@NODE@|$(command -v node)|g" \
    "$APP_DIR/deploy/systemd/$unit" > "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable od-os-backend od-os-web od-os.target
systemctl restart od-os.target
echo "Done: http://<server-ip>:3100   Logs: journalctl -u od-os-backend -f"
