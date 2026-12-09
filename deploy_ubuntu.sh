#!/usr/bin/env bash
set -Eeuo pipefail

SERVICE_NAME="telegram-project-bot"
UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
RUN_USER="$(id -un)"
VENV_DIR="${PROJECT_DIR}/.venv"
CONFIG_FILE="${PROJECT_DIR}/config.env"
BOT_FILE="${PROJECT_DIR}/telegram_project_bot.py"
REQUIREMENTS_FILE="${PROJECT_DIR}/requirements.txt"
CSV_FILE="${PROJECT_DIR}/NAN_5G-P2_QuyHoachVatLy.csv"

usage() {
    cat <<EOF
Usage: $0 [deploy|status|logs|restart|stop]

Deploys the bot as a systemd service without moving project files.
EOF
}

systemd_quote() {
    local value="$1"
    value="${value//\\/\\\\}"
    value="${value//\"/\\\"}"
    value="${value//%/%%}"
    printf '"%s"' "$value"
}

command="${1:-deploy}"
case "$command" in
    deploy)
        ;;
    status)
        exec sudo systemctl status "${SERVICE_NAME}.service" --no-page
        ;;
    logs)
        exec sudo journalctl -u "${SERVICE_NAME}.service" -n 100 --no-page
        ;;
    restart)
        exec sudo systemctl restart "${SERVICE_NAME}.service"
        ;;
    stop)
        exec sudo systemctl stop "${SERVICE_NAME}.service"
        ;;
    -h|--help|help)
        usage
        exit 0
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac

for file in "$CONFIG_FILE" "$BOT_FILE" "$REQUIREMENTS_FILE" "$CSV_FILE"; do
    if [[ ! -f "$file" ]]; then
        printf 'Required project file is missing: %s\n' "$file" >&2
        exit 1
    fi
done

if [[ ! -w "$PROJECT_DIR" ]]; then
    printf 'The current user must be able to write to the project directory: %s\n' \
        "$PROJECT_DIR" >&2
    exit 1
fi

if ! command -v systemctl >/dev/null 2>&1 || [[ ! -d /run/systemd/system ]]; then
    printf 'systemd is not running. Run this script on an Ubuntu server with systemd.\n' >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    printf 'python3 is required. Install Python 3 before deploying.\n' >&2
    exit 1
fi

if ! python3 -m venv --help >/dev/null 2>&1; then
    printf 'Python venv is unavailable. Install the python3-venv package.\n' >&2
    exit 1
fi

if ! grep -Eq '^BOT_TOKEN=.+$' "$CONFIG_FILE" \
    || ! grep -Eq '^GROUP_ID=-?[0-9]+$' "$CONFIG_FILE"; then
    printf 'Set BOT_TOKEN and numeric GROUP_ID in %s before deploying.\n' \
        "$CONFIG_FILE" >&2
    exit 1
fi
if grep -q '^BOT_TOKEN=PASTE_YOUR_TELEGRAM_BOT_TOKEN_HERE$' "$CONFIG_FILE"; then
    printf 'Replace the sample BOT_TOKEN in %s before deploying.\n' "$CONFIG_FILE" >&2
    exit 1
fi

chmod 600 "$CONFIG_FILE"
python3 -m venv "$VENV_DIR"
"${VENV_DIR}/bin/python" -m pip install --disable-pip-version-check -r "$REQUIREMENTS_FILE"
"${VENV_DIR}/bin/python" -m py_compile "$BOT_FILE"
"${VENV_DIR}/bin/python" -c \
    'import runpy, sys; from pathlib import Path; bot=runpy.run_path(sys.argv[1]); bot["load_config"](Path(sys.argv[2])); bot["load_projects"](Path(sys.argv[3]))' \
    "$BOT_FILE" "$CONFIG_FILE" "$CSV_FILE"

unit_file="$(mktemp)"
trap 'rm -f "$unit_file"' EXIT
{
    printf '[Unit]\n'
    printf 'Description=Telegram project lookup bot\n'
    printf 'Wants=network-online.target\n'
    printf 'After=network-online.target\n'
    printf 'StartLimitIntervalSec=0\n\n'
    printf '[Service]\n'
    printf 'Type=simple\n'
    printf 'User=%s\n' "$RUN_USER"
    printf 'WorkingDirectory=%s\n' "$(systemd_quote "$PROJECT_DIR")"
    printf 'ExecStart=%s %s\n' \
        "$(systemd_quote "${VENV_DIR}/bin/python")" \
        "$(systemd_quote "$BOT_FILE")"
    printf 'Restart=on-failure\n'
    printf 'RestartSec=10\n'
    printf 'TimeoutStopSec=30\n'
    printf 'UMask=0077\n'
    printf 'NoNewPrivileges=true\n'
    printf 'PrivateTmp=true\n'
    printf 'ProtectSystem=strict\n'
    printf 'ProtectHome=read-only\n\n'
    printf '[Install]\n'
    printf 'WantedBy=multi-user.target\n'
} > "$unit_file"

sudo install -o root -g root -m 0644 "$unit_file" "$UNIT_PATH"
sudo systemctl daemon-reload
sudo systemctl enable --now "${SERVICE_NAME}.service"
sudo systemctl --no-pager --full status "${SERVICE_NAME}.service"
