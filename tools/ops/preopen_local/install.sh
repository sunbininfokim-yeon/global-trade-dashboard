#!/bin/bash
# Install or update the weekday pre-open forecast job on this Mac (no sudo).
#   install.sh             copy the scripts and (re)load the launchd job
#   install.sh uninstall   unload the job; ~/.chokepoint-preopen is kept
set -euo pipefail
LABEL=com.chokemonitor.preopen-forecast
DEST="$HOME/.chokepoint-preopen"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
SRC="$(cd "$(dirname "$0")" && pwd)"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
if [ "${1:-}" = uninstall ]; then rm -f "$PLIST"; echo "removed $LABEL"; exit 0; fi

mkdir -p "$DEST"
cp "$SRC/preopen_local.py" "$SRC/preopen_inputs.py" "$DEST/"
/usr/bin/python3 - "$PLIST" "$LABEL" "$DEST" "$HOME" <<'PY'
import plistlib, sys
path, label, dest, home = sys.argv[1:]
# US close is 06:00 KST (05:00 in summer); the engine refuses from 08:30 KST.
slots = [(6, 35), (7, 5), (7, 35), (8, 0), (8, 15)]
plistlib.dump({
    "Label": label,
    "ProgramArguments": ["/usr/bin/python3", f"{dest}/preopen_local.py"],
    "WorkingDirectory": dest,
    "EnvironmentVariables": {"PATH": f"{home}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "TZ": "Asia/Seoul",
                             "LANG": "en_US.UTF-8", "PYTHONUNBUFFERED": "1"},
    "StartCalendarInterval": [{"Weekday": d, "Hour": h, "Minute": m} for d in range(1, 6) for h, m in slots],
    "RunAtLoad": False,
    "StandardOutPath": f"{dest}/preopen.log", "StandardErrorPath": f"{dest}/preopen.log",
}, open(path, "wb"))
PY
plutil -lint -s "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "installed $LABEL (log: $DEST/preopen.log)"
