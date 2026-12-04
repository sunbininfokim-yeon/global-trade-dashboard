from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from macro_monitor import eu6_public_series as eu  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402


def test_every_country_has_six_tabs_and_unique_cards():
    for iso, cards in eu.CARDS_BY_ISO.items():
        ids = [c.spec.id for c in cards]
        assert len(ids) == len(set(ids)), iso
        assert {c.category for c in cards} == {"liquidity", "rates", "fx", "equity", "growth", "inflation"}, iso
        assert all(c.spec.fmt in ups._FORMATS for c in cards), iso


def test_euro_members_use_the_ecb_rate_and_others_their_own():
    for iso, (_, _, cur, _, own) in eu.COUNTRIES.items():
        ids = {c.spec.id for c in eu.CARDS_BY_ISO[iso]}
        assert ("deposit_facility" in ids) == (cur == "EUR") == (own is None)
        assert ("spread_vs_bund" in ids) == (iso != "DEU")


def test_registered_everywhere_the_pack_needs_them():
    countries = {c["iso3"] for c in json.loads((ROOT / "config" / "countries.json").read_text())["countries"]}
    spec = json.loads((ROOT / "config" / "series.spec.json").read_text())
    catalog = {s["id"] for s in spec["series"]}
    for iso, cards in eu.CARDS_BY_ISO.items():
        assert iso in countries and iso in spec["country_series"]
        assert {c.spec.id for c in cards} <= catalog
