#!/usr/bin/env bash
# Update DQuestReview on the server to the latest version, keeping all data.
#   sudo bash /opt/dquest/packaging/server/update.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo." >&2; exit 1; }
cd "$APP_DIR"
echo "==> Backing up the database first"
dquest-admin backup || echo "(backup skipped: run setup.sh once first)"
echo "==> Downloading the latest version"
git pull --ff-only
echo "==> Updating Python packages"
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m compileall -q dquest >/dev/null || true
systemctl restart dquest
sleep 2
systemctl is-active --quiet dquest && echo "==> Updated and running." || { echo "The app did not restart. See: journalctl -u dquest -n 50"; exit 1; }
