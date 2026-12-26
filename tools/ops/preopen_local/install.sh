#!/bin/bash
# Install or update the forecast jobs on this Mac (no sudo).
#   install.sh             copy the scripts and (re)load both launchd jobs
#   install.sh uninstall   unload both jobs; ~/.chokepoint-preopen is kept
set -euo pipefail
FORECAST=com.chokemonitor.preopen-forecast
DISPATCH=com.chokemonitor.semis-dispatch
DEST="$HOME/.chokepoint-preopen"
AGENTS="$HOME/Library/LaunchAgents"
SRC="$(cd "$(dirname "$0")" && pwd)"

for label in "$FORECAST" "$DISPATCH"; do
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  if [ "${1:-}" = uninstall ]; then rm -f "$AGENTS/$label.plist"; echo "removed $label"; fi
done
if [ "${1:-}" = uninstall ]; then exit 0; fi

mkdir -p "$DEST"
cp "$SRC"/preopen_local.py "$SRC"/preopen_inputs.py "$SRC"/dispatch_semis.py "$DEST/"
/usr/bin/python3 - "$AGENTS" "$DEST" "$HOME" "$FORECAST" "$DISPATCH" <<'PY'
import plistlib, sys
agents, dest, home, forecast, dispatch = sys.argv[1:]
jobs = [
    # US close is 06:00 KST (05:00 in summer); the engine refuses from 08:30 KST.
    (forecast, "preopen_local.py", "preopen.log", [(6, 35), (7, 5), (7, 35), (8, 0), (8, 15)]),
    # Windows are in dispatch_semis.py; repeated slots are retries.
    (dispatch, "dispatch_semis.py", "dispatch.log", [(6, 40), (7, 20), (8, 10), (16, 5), (17, 20), (18, 30), (20, 30)]),
]
for label, script, log, slots in jobs:
    with open(f"{agents}/{label}.plist", "wb") as f:
        plistlib.dump({
            "Label": label,
            "ProgramArguments": ["/usr/bin/python3", f"{dest}/{script}"],
            "WorkingDirectory": dest,
            "EnvironmentVariables": {"PATH": f"{home}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "TZ": "Asia/Seoul",
                                     "LANG": "en_US.UTF-8", "PYTHONUNBUFFERED": "1"},
            "StartCalendarInterval": [{"Weekday": d, "Hour": h, "Minute": m} for d in range(1, 6) for h, m in slots],
            "RunAtLoad": False,
            "StandardOutPath": f"{dest}/{log}", "StandardErrorPath": f"{dest}/{log}",
        }, f)
PY
for label in "$FORECAST" "$DISPATCH"; do
  plutil -lint -s "$AGENTS/$label.plist"
  launchctl bootstrap "gui/$(id -u)" "$AGENTS/$label.plist"
  echo "installed $label"
done
