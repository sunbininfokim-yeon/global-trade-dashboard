import unittest

from shipping_capacity import shipping_insurance as si

PAGE = """<html><body><h1>Listed Areas</h1>
<p>JWLA-032 superseded.</p>
<p>The current circular is JWLA-033, issued 3 June 2026.</p>
<a href="/media/JWLA-033.pdf">JWLA-033</a> <a href="/media/JWLA-032.pdf">old</a>
<script>var x = "Taiwan";</script></body></html>"""
PDF_LIKE_TEXT = "Listed areas: Persian or Arabian Gulf and adjacent waters; Red Sea; Ukraine and Russia (Black Sea)."
CFG = {"jwc": {"page_url": "https://example.test/listed-areas/", "source_name": "JWC"},
       "areas": [
           {"id": "gulf_hormuz", "name_ko": "만", "corridors": ["hormuz"], "keywords": ["Persian or Arabian Gulf"]},
           {"id": "red_sea", "name_ko": "홍해", "corridors": ["bab_el_mandeb", "suez"], "keywords": ["Red Sea"]},
           {"id": "taiwan", "name_ko": "대만", "corridors": ["taiwan_strait"], "keywords": ["Taiwan"]}]}
TRADE_MIX = {"generated_at": "t", "corridors": [
    {"id": "suez", "name_ko": "수에즈", "container_core_usd": 2e12, "container_core_teu_est": 1, "top_chapters": []},
    {"id": "taiwan_strait", "name_ko": "대만", "container_core_usd": 3e12, "container_core_teu_est": 1, "top_chapters": []}],
    "closures": [{"id": "suez", "via_ko": "희망봉", "avg_extra_nm": 3690, "avg_extra_days": 9.6}],
    "observed_check": {"corridors": [{"id": "suez", "vs_baseline": 0.25, "latest_date": "2026-12-06"}]}}


class ParseTest(unittest.TestCase):
    def test_latest_circular_date_and_pdf(self):
        p = si.parse_jwc_page(PAGE, CFG["jwc"]["page_url"])
        self.assertEqual(p["circular"], "JWLA-033")
        self.assertEqual(p["circular_date"], "2026-06-03")
        self.assertEqual(p["latest_pdf_url"], "https://example.test/media/JWLA-033.pdf")
        self.assertNotIn("Taiwan", p["page_text"])  # scripts stripped

    def test_area_match_has_excerpt(self):
        areas = {a["id"]: a for a in si.match_areas(PDF_LIKE_TEXT, CFG["areas"])}
        self.assertTrue(areas["red_sea"]["listed"])
        self.assertIn("Red Sea", areas["red_sea"]["excerpt"])
        self.assertFalse(areas["taiwan"]["listed"])


class CountryTest(unittest.TestCase):
    def test_masks_sea_names_and_flags_partial(self):
        text = ("Africa Benin Gulf of Guinea, waters as defined overleaf Nigeria Somalia Sudan South Sudan "
                "Middle East Iran Oman Persian/Arabian Gulf, Gulf of Oman South America Guyana, but only calls to offshore installations "
                "Venezuela London United Kingdom")
        names = {"BEN": "Benin", "GIN": "Guinea", "NGA": "Nigeria", "SOM": "Somalia", "SDN": "Sudan", "SSD": "South Sudan",
                 "IRN": "Iran", "OMN": "Oman", "GUY": "Guyana", "VEN": "Venezuela", "GBR": "United Kingdom"}
        rows = {r["iso3"]: r for r in si.match_countries(text, names, {"exclude_iso3": ["GBR"]}, CFG["areas"])}
        self.assertNotIn("GIN", rows)
        self.assertNotIn("GBR", rows)
        self.assertIn("SSD", rows)
        self.assertIn("SDN", rows)
        self.assertIn("OMN", rows)  # the country, not only "Gulf of Oman"
        self.assertTrue(rows["GUY"]["partial"])
        self.assertFalse(rows["SOM"]["partial"])

    def test_partial_only_when_listing_is_limited(self):
        text = "Russia within the following areas: a. River Don Iraq, including all Iraqi offshore oil terminals Mozambique and Tanzania enclosed by the following"
        names = {"RUS": "Russia", "IRQ": "Iraq", "MOZ": "Mozambique"}
        rows = {r["iso3"]: r for r in si.match_countries(text, names, {"aliases": {"Tanzania": "TZA"}}, CFG["areas"])}
        self.assertTrue(rows["RUS"]["partial"])
        self.assertFalse(rows["IRQ"]["partial"])
        self.assertTrue(rows["MOZ"]["partial"])
        self.assertTrue(rows["TZA"]["partial"])


class ScopeTest(unittest.TestCase):
    def test_boundary_page_limits_and_partial_alias(self):
        rows = [{"iso3": "RUS", "name_en": "Russia", "scope_en": "Russia", "partial": False},
                {"iso3": "MOZ", "name_en": "Cabo Delgado", "scope_en": "Cabo Delgado", "partial": False},
                {"iso3": "IRN", "name_en": "Iran", "scope_en": "Iran", "partial": False}]
        full = "Europe Russia Middle East Iran ... Russia within the following areas: a. River Don"
        out = {r["iso3"]: r for r in si.refine_scope(rows, full, {"partial_aliases": ["Cabo Delgado"]})}
        self.assertTrue(out["RUS"]["partial"])
        self.assertIn("River Don", out["RUS"]["scope_en"])
        self.assertTrue(out["MOZ"]["partial"])
        self.assertFalse(out["IRN"]["partial"])


class AliasTest(unittest.TestCase):
    def test_area_keyword_that_is_an_alias_is_not_masked(self):
        areas = [{"id": "moz", "keywords": ["Cabo Delgado"]}]
        rows = si.match_countries("Africa Benin Cabo Delgado, waters as defined", {"BEN": "Benin"}, {"aliases": {"Cabo Delgado": "MOZ"}}, areas)
        self.assertIn("MOZ", [r["iso3"] for r in rows])


class TierTest(unittest.TestCase):
    MIX = {"observed_check": {"corridors": [{"id": "bab_el_mandeb", "vs_baseline": 0.07}, {"id": "hormuz", "vs_baseline": 0.6}]},
           "closures": [{"id": "bab_el_mandeb", "avg_extra_nm": 3949}, {"id": "hormuz", "avg_extra_nm": None}]}
    EVENTS = [{"event_id": "hormuz_conflict_2026", "chokepoint_id": "hormuz", "start_date": "2026-03-01", "end_date": "2026-06-18",
               "qualitative_behavior_constraints": ["no safe transit"], "sources": [{"name": "IMO", "url": "u"}]}]
    TREND = [{"chokepoint_id": "hormuz", "metric_key": "tanker", "yoy_pct": [-99.0] * 14, "latest_yoy_pct": -99.0, "latest_date": "2026-12-20"},
             {"chokepoint_id": "bosporus", "metric_key": "all", "yoy_pct": [-38.0] * 14, "latest_yoy_pct": -38.0, "latest_date": "2026-12-20"}]

    def tiers(self, today):
        areas = [{"id": "gulf_hormuz", "listed": True, "corridors": ["hormuz"]},
                 {"id": "red_sea", "listed": True, "corridors": ["bab_el_mandeb"]},
                 {"id": "black_sea", "listed": True, "corridors": []},
                 {"id": "libya", "listed": True, "corridors": []},
                 {"id": "taiwan", "listed": False, "corridors": ["taiwan_strait"]}]
        src = [{"id": "gulf_hormuz", "signal_chokepoints": ["hormuz"]}, {"id": "red_sea"},
               {"id": "black_sea", "signal_chokepoints": ["bosporus"], "cover_tier_override": 3}, {"id": "libya"}, {"id": "taiwan"}]
        si.apply_cover_tiers(areas, src, self.EVENTS, self.TREND, self.MIX, today)
        return {a["id"]: a for a in areas}

    def test_rules(self):
        from datetime import date
        a = self.tiers(date(2026, 12, 26))
        self.assertEqual((a["gulf_hormuz"]["cover_tier"], a["gulf_hormuz"]["cover_tier_basis"]), (3, "auto"))
        self.assertEqual(a["gulf_hormuz"]["signals"]["reasons"], ["ais_drop", "event_recent"])
        self.assertEqual(a["red_sea"]["signals"]["reasons"], ["structural_low"])
        self.assertEqual((a["black_sea"]["cover_tier"], a["black_sea"]["cover_tier_basis"], a["black_sea"]["auto_tier"]), (3, "override", 2))
        self.assertEqual(a["libya"]["cover_tier"], 2)
        self.assertEqual(a["taiwan"]["cover_tier"], 1)

    def test_event_ages_out(self):
        from datetime import date
        a = self.tiers(date(2027, 7, 1))
        self.assertNotIn("event_recent", a["gulf_hormuz"]["signals"]["reasons"])


class PdfTest(unittest.TestCase):
    def test_boundary_pages_skipped_and_date_found(self):
        listing = "JWC Listed Areas Africa Benin Europe Belarus south of horizontal line at 52° 30' N JWLA-035 16th September 2026"
        bounds = "Gulf of Guinea: Gabon 0°40'S, 8°42'E; Pakistan coastline at 25°19'N, 65°E; 10°48'N, 60°15'E"
        self.assertNotIn("Gabon", si.listing_text([listing, bounds]))
        self.assertIn("Belarus", si.listing_text([listing, bounds]))
        self.assertEqual(si.date_near(listing, "JWLA-035"), "2026-09-16")


class BuildTest(unittest.TestCase):
    def fetcher(self, url):
        return PAGE.encode() if url.endswith("/") else b"%PDF broken"

    def test_build_links_corridors(self):
        cfg = {**CFG, "countries": {"geojson_url": "https://example.test/geo.json", "aliases": {"UAE": "ARE"}}}
        page = PAGE.replace("</h1>", "</h1><p>Iran, UAE</p>").encode()
        geo = b'{"features": [{"id": "IRN", "properties": {"name": "Iran"}}]}'
        out = si.build(cfg, TRADE_MIX, None, lambda u: geo if u.endswith("geo.json") else page if u.endswith("/") else b"%PDF broken")
        self.assertEqual(out["status"], "ok")
        self.assertEqual([c["iso3"] for c in out["jwc"]["listed_countries"]], ["IRN", "ARE"])
        suez = next(c for c in out["corridors"] if c["id"] == "suez")
        self.assertEqual(suez["detour_extra_nm"], 3690)
        self.assertEqual(suez["observed_vs_baseline"], 0.25)
        tw = next(c for c in out["corridors"] if c["id"] == "taiwan_strait")
        self.assertEqual(tw["jwc_listed_areas"], [])

    def test_missing_country_list_kept_only_from_same_circular(self):
        cfg = {**CFG, "countries": {"geojson_url": "https://example.test/geo.json"}}

        def fetcher(url):
            if url.endswith("geo.json"):
                raise OSError("timeout")
            return self.fetcher(url)
        old = [{"iso3": "IRN", "name_en": "Iran", "scope_en": "Iran", "partial": False}]
        prev = {"jwc": {"circular": "JWLA-033", "fetched_at": "2026-12-19", "listed_countries": old}}
        out = si.build(cfg, TRADE_MIX, prev, fetcher)
        self.assertEqual(out["jwc"]["listed_countries"], old)
        self.assertEqual(out["jwc"]["listed_countries_fetched_at"], "2026-12-19")
        self.assertEqual(out["status"], "partial")
        again = si.build(cfg, TRADE_MIX, out, fetcher)  # a second miss keeps the original date
        self.assertEqual(again["jwc"]["listed_countries_fetched_at"], "2026-12-19")
        other = si.build(cfg, TRADE_MIX, {"jwc": {**prev["jwc"], "circular": "JWLA-032"}}, fetcher)
        self.assertFalse(other["jwc"]["listed_countries"])
        self.assertEqual(other["status"], "partial")

    def test_failed_fetch_keeps_previous_as_stale(self):
        def boom(url):
            raise OSError("blocked")
        prev = {"jwc": {"status": "ok", "circular": "JWLA-033", "areas": []}}
        out = si.build(CFG, TRADE_MIX, prev, boom)
        self.assertEqual(out["jwc"]["status"], "stale")
        self.assertEqual(out["status"], "partial")
        self.assertIsNone(si.build(CFG, TRADE_MIX, None, boom))


if __name__ == "__main__":
    unittest.main()
