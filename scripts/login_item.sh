#!/usr/bin/env bash
# Run SnapTeX in the background at every login on macOS, without a terminal.
#
#   ./scripts/login_item.sh install     start it now and at every login
#   ./scripts/login_item.sh restart     after changing .env or config.toml
#   ./scripts/login_item.sh uninstall
#
# It runs this clone's main.py, with .env and config.toml from here, and
# writes its output to ~/Library/Logs/SnapTeX.log.
set -e

cd "$(dirname "$0")/.."

LABEL=io.github.marischn.snaptex
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SERVICE="gui/$(id -u)/$LABEL"
LOG="$HOME/Library/Logs/SnapTeX.log"

stop() {
    launchctl bootout "$SERVICE" 2>/dev/null || true
    # bootout returns before the old process is gone.
    while launchctl print "$SERVICE" >/dev/null 2>&1; do sleep 0.2; done
}

case "$1" in
install)
    uv sync --quiet
    mkdir -p "$(dirname "$PLIST")" "$(dirname "$LOG")"
    # Python, not uv: macOS asks for permissions on behalf of the program
    # launchd starts, and they would otherwise go to uv. KeepAlive restarts
    # SnapTeX when it exits, e.g. because Ollama wasn't up yet at login.
    cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$PWD/.venv/bin/python</string>
        <string>-u</string>
        <string>$PWD/main.py</string>
    </array>
    <key>WorkingDirectory</key>
    <string>$PWD</string>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$LOG</string>
    <key>StandardErrorPath</key>
    <string>$LOG</string>
</dict>
</plist>
EOF
    stop
    launchctl bootstrap "gui/$(id -u)" "$PLIST"
    echo "SnapTeX runs in the background now and at every login. Output: $LOG"
    ;;
restart)
    launchctl kickstart -k "$SERVICE"
    ;;
uninstall)
    stop
    rm -f "$PLIST"
    ;;
*)
    echo "Usage: $0 install|restart|uninstall" >&2
    exit 1
    ;;
esac
