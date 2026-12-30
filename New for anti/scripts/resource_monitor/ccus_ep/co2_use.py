"""Where the CO2 goes. Every CCUS record must say so, "unknown" included."""
import json
from pathlib import Path

FILE = Path(__file__).with_name('co2_use.json')
USES = {'product', 'process', 'eor', 'egr', 'storage', 'unknown'}


def apply(areas):
    known = json.loads(FILE.read_text(encoding='utf8'))
    used = set()
    for a in areas:
        if a['theme'] != 'ccus':
            continue
        # The Boundary Dam record carries its quarter in the id.
        key = next((k for k in known if k == str(a['id']) or (k.endswith('-') and str(a['id']).startswith(k))), None)
        if key is None:
            raise ValueError(('CO2 use not reviewed', a['id']))
        if known[key]['use'] not in USES:
            raise ValueError(('unknown CO2 use', a['id']))
        used.add(key)
        a['co2'] = known[key]
    if set(known) - used:
        raise ValueError(('CO2 use without a record', sorted(set(known) - used)))
