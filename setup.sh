#!/usr/bin/env bash
# yt-grab setup: installs dependencies and starts the web app on a port you choose.
#
# Usage:
#   ./setup.sh                 # install and run on port 8080
#   ./setup.sh 5050            # install and run on port 5050
#   ./setup.sh --port 5050     # same
#   ./setup.sh --install-only  # install, don't run
#   ./setup.sh --service 5050  # install as a systemd service (Linux, needs sudo)
#
# Environment overrides: YTGRAB_HOST (default 0.0.0.0), YTGRAB_PORT.
set -euo pipefail

cd "$(dirname "$0")"
APP_DIR="$(pwd)"
PORT="${YTGRAB_PORT:-8080}"
HOST="${YTGRAB_HOST:-0.0.0.0}"
INSTALL_ONLY=0
SERVICE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    -p|--port) PORT="$2"; shift 2 ;;
    --host) HOST="$2"; shift 2 ;;
    --install-only) INSTALL_ONLY=1; shift ;;
    --service) SERVICE=1; shift ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    [0-9]*) PORT="$1"; shift ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

if ! [[ "$PORT" =~ ^[0-9]+$ ]] || (( PORT < 1 || PORT > 65535 )); then
  echo "Invalid port: $PORT" >&2; exit 1
fi

say() { printf '\033[1;31m==>\033[0m %s\n' "$*"; }
SUDO=""; [[ $EUID -ne 0 ]] && command -v sudo >/dev/null && SUDO="sudo"

install_pkgs() {
  # $@ = package names; installs with whatever package manager is available
  if   command -v apt-get >/dev/null; then $SUDO apt-get update -qq && $SUDO apt-get install -y "$@"
  elif command -v dnf     >/dev/null; then $SUDO dnf install -y "$@"
  elif command -v yum     >/dev/null; then $SUDO yum install -y "$@"
  elif command -v pacman  >/dev/null; then $SUDO pacman -Sy --noconfirm "$@"
  elif command -v zypper  >/dev/null; then $SUDO zypper install -y "$@"
  elif command -v apk     >/dev/null; then $SUDO apk add "$@"
  elif command -v brew    >/dev/null; then brew install "$@"
  else echo "No supported package manager found. Please install: $*" >&2; exit 1
  fi
}

# --- Python 3.10+ ---
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    PY="$c"; break
  fi
done
if [[ -z "$PY" ]]; then
  say "Installing Python 3"
  if command -v brew >/dev/null; then install_pkgs python; else install_pkgs python3 python3-venv python3-pip; fi
  PY=python3
fi
say "Using $($PY --version)"

# venv module (Debian/Ubuntu ship it separately)
if ! "$PY" -c 'import venv, ensurepip' 2>/dev/null; then
  say "Installing python3-venv"
  install_pkgs python3-venv
fi

# --- ffmpeg ---
if ! command -v ffmpeg >/dev/null; then
  say "Installing ffmpeg"
  install_pkgs ffmpeg
fi

# --- virtualenv + Python deps ---
if [[ ! -d .venv ]]; then
  say "Creating virtual environment"
  "$PY" -m venv .venv
fi
say "Installing Python packages"
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q --upgrade -r requirements.txt

say "Install complete"

# --- optional systemd service ---
if (( SERVICE )); then
  command -v systemctl >/dev/null || { echo "systemd not available" >&2; exit 1; }
  say "Installing systemd service yt-grab on port $PORT"
  $SUDO tee /etc/systemd/system/yt-grab.service >/dev/null <<EOF
[Unit]
Description=yt-grab web app
After=network.target

[Service]
User=$(id -un)
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python $APP_DIR/app.py --host $HOST --port $PORT
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF
  $SUDO systemctl daemon-reload
  $SUDO systemctl enable --now yt-grab
  say "Service running: http://localhost:$PORT  (logs: journalctl -u yt-grab -f)"
  exit 0
fi

(( INSTALL_ONLY )) && { say "Run later with: ./setup.sh $PORT"; exit 0; }

say "Starting yt-grab on http://localhost:$PORT  (Ctrl+C to stop)"
exec .venv/bin/python app.py --host "$HOST" --port "$PORT"
