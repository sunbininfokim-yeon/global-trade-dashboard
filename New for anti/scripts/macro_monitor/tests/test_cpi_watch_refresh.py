import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from unittest.mock import patch

from macro_monitor.cpi.pre_release_archive import carry_forward
from macro_monitor.cpi.focus_ppi import SERIES as PPI_SERIES, observation as ppi_observation, parse_csv
from refresh_us_cpi_watch import (
    CALENDAR, CALENDAR_ICS, ENERGY, ZORI_DATA, energy_obs, ical_releases, confirm, fred_cpi_day, next_release, nyfed_cpi_day, plan, promotion,
    rate_events, refresh, releases, save, shift,
    weekly_points, seasonal_energy_obs,
)


class WatchRefreshTests(unittest.TestCase):
    def test_ppi_context_uses_exact_periods_and_never_becomes_a_briefing_alert(self):
        ids = [spec[1] for spec in PPI_SERIES.values()]
        csv = "\n".join([
            "observation_date," + ",".join(ids),
            *(obs_date + ("," + value) * len(ids) for obs_date, value in [
                ("2025-10-01", "100"), ("2026-08-01", "105"),
                ("2026-10-01", "110"), ("2026-12-01", "300"),
            ]),
        ])
        levels = parse_csv(csv)[ids[0]]
        today = date(2026, 12, 4)
        obs = ppi_observation(levels, "2026-11", today)
        self.assertEqual(obs["reference_period"], "2026-10")
        self.assertIsNone(obs["mom_pct"])  # Don't compare to August when September is missing.
        self.assertEqual(obs["yoy_pct"], 10)
        self.assertEqual(obs["adjustment"], "NSA")
        self.assertEqual(ppi_observation(levels, "2027-01", today)["reference_period"], "2026-12")
        self.assertEqual(ppi_observation(levels, "2027-02", today)["status"], "stale")
        self.assertEqual(promotion([{"id": next(iter(PPI_SERIES)), "observation": obs}],
                                   "2026-11", "2026-12-10"), ([], []))
        with self.assertRaises(ValueError):
            parse_csv(csv.replace(ids[0], "unexpected"))

    def test_heating_oil_excludes_offseason_even_at_october_boundary(self):
        prices = {date(2026, 9, 28): 6, date(2026, 10, 5): 4, date(2026, 10, 12): 5}
        today = date(2026, 10, 12)
        self.assertEqual(seasonal_energy_obs(prices, "2026-09", today)["status"], "outside_weekly_season")
        obs = seasonal_energy_obs(prices, "2026-10", today)
        self.assertIsNone(obs["prior_month_matched_weeks_pct"])
        self.assertEqual(obs["week_over_week_pct"], 25)
        self.assertNotIn("market_screen", obs)

    def test_propane_is_only_in_headline_and_skips_fetch_in_offseason(self):
        key = "eia_residential_propane"
        series, title = ENERGY[key]
        source = "propane-price"
        for ref, today, expected in (("2026-11", date(2026, 12, 4), "observed"),
                                     ("2026-09", date(2026, 10, 9), "outside_weekly_season")):
            with self.subTest(ref=ref):
                calls = []
                row = {"id": key, "source_url": source, "headline_only": True}
                report = {"reference_period": shift(ref, -1), "external_prices": [row]}

                def fetch(url):
                    calls.append(url)
                    return (f"{series}w.xls {title} (Dollars per Gallon)"
                            "<tr><td class='B6'>2026-Nov</td><td class='B5'>11/30</td><td class='B3'>2.804</td></tr>")

                with patch("refresh_us_cpi_watch.build", return_value=report), \
                     patch("refresh_us_cpi_watch.read_json", return_value={"orders": []}), \
                     patch("refresh_us_cpi_watch.next_release", return_value=(
                         "weekly", ref, today + timedelta(days=6), "test", CALENDAR)):
                    result = refresh(today, fetch=fetch)
                self.assertEqual(row["observation"]["status"], expected)
                brief = result["briefing"]
                self.assertEqual(brief["alerts"], [])
                self.assertEqual(brief["news_ids"], [])
                self.assertEqual(brief["headline_only_news_ids"], [key] if expected == "observed" else [])
                self.assertEqual(calls, [source] if expected == "observed" else [])

    def test_ics_fallback_explicit_month_and_eastern_time(self):
        raw = ("BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\n"
               "SUMMARY:Consumer Price Index for Novem\r\n ber 2026\r\n"
               "DTSTART:20261210T133000Z\r\nEND:VEVENT\r\n"
               "BEGIN:VEVENT\r\nSUMMARY:Consumer Price Index\r\nDTSTART:20270113T133000Z\r\n"
               "END:VEVENT\r\nEND:VCALENDAR")
        self.assertEqual(ical_releases(raw), {"2026-11": "2026-12-10"})

        def fetch(url):
            if url == CALENDAR:
                raise OSError("blocked")
            return raw

        self.assertEqual(next_release(date(2026, 12, 7), False, fetch),
                         ("pre_release", "2026-11", date(2026, 12, 10), "live_ical", CALENDAR_ICS))

    def test_november_capture_survives_rotation(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "watch.json"
            report = {"schema_version": "us-cpi-watch-v1",
                      "briefing": {"as_of_eastern": "2026-12-11", "target_reference_period": "2026-12",
                                   "release_date": "2027-01-13"}, "external_prices": []}
            save(report, path)
            from refresh_us_cpi_watch import read_json
            old = read_json(path)
            nov = old["pre_release_archive"]["2026-11"]["eia_gasoline"]["first_alert"]
            self.assertEqual(nov["alert_id"], "pre_cpi:eia_gasoline:2026-11")
            self.assertEqual(nov["external_price"]["observation"]["prior_month_matched_weeks_pct"], -9.227)
            save(report, path)
            self.assertEqual(read_json(path), old)

    def test_archive_keeps_first_alert_and_last_quote_not_post_release(self):
        def shot(day, pct, alert=None):
            alerts = [{"source_id": "eia_gasoline", "target_reference_period": "2026-11",
                       "id": alert}] if alert else []
            return {"briefing": {"target_reference_period": "2026-11", "as_of_eastern": day,
                                 "release_date": "2026-12-10", "alerts": alerts},
                    "external_prices": [{"id": "eia_gasoline", "source_url": "https://www.eia.gov/",
                                          "observation": {"status": "observed", "reference_period": "2026-11",
                                                          "observed_on": "2026-11-23", "matched_weeks": 4,
                                                          "prior_month_matched_weeks_pct": pct}}]}

        first = shot("2026-12-01", -9, "gas-alert")
        later = shot("2026-12-08", -6)
        archive = carry_forward(later, {}, first)
        final = carry_forward(shot("2026-12-10", 45), {"pre_release_archive": archive}, {})
        self.assertEqual(final, archive)
        row = final["2026-11"]["eia_gasoline"]
        self.assertEqual(row["first_alert"]["alert_id"], "gas-alert")
        self.assertEqual(row["latest"]["external_price"]["observation"]["prior_month_matched_weeks_pct"], -6)

    def test_eia_series_identity_and_missing_quote(self):
        series, name = ENERGY["eia_gasoline"]
        html = (f"{series}w.xls {name} (Dollars per Gallon)"
                "<tr><td class='B6'>2026-Nov</td><td class='B5'>11/02</td><td class='B3'>4.290</td>"
                "<td class='B5'>11/09</td><td class='B3'>NA</td></tr>")
        self.assertEqual(weekly_points(html, "eia_gasoline"), {date(2026, 11, 2): 4.29})
        with self.assertRaises(ValueError):
            weekly_points(html, "eia_jet")

    def test_older_run_cannot_replace_newer(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            report = {"schema_version": "test", "briefing": {"as_of_eastern": "2026-11-26"}}
            save(report, path)
            saved = path.read_bytes()
            report["briefing"]["as_of_eastern"] = "2026-11-25"
            with self.assertRaises(ValueError):
                save(report, path)
            self.assertEqual(path.read_bytes(), saved)

    def test_calendar_weekend_and_retry(self):
        table = ("Schedule of Releases for the Consumer Price Index"
                 "<table><tr><th>November 2026</th><td>Dec. 10, 2026</td></tr></table>")
        dates = releases(table)
        for n, mode in [(4, "weekly"), (5, None), (7, "pre_release"), (9, "pre_release")]:
            self.assertEqual(plan(dates, date(2026, 12, n))[:2], (mode, "2026-11"))
        with self.assertRaises(ValueError):
            plan(dates, date(2026, 12, 10))

    def test_matched_weeks_not_following_month_or_previous_available_quote(self):
        points = {date(2026, m, d): v for m, d, v in
                  [(10, 5, 4), (10, 12, 20), (10, 19, 4), (11, 2, 4), (11, 16, 2), (12, 7, 50)]}
        obs = energy_obs(points, "2026-11", date(2026, 12, 7))
        self.assertEqual(obs["observed_on"], "2026-11-16")
        self.assertEqual(obs["prior_month_matched_weeks_pct"], -25)
        self.assertIsNone(obs["week_over_week_pct"])
        self.assertEqual(obs["status"], "stale")
        self.assertEqual(energy_obs({}, "2026-11", date(2026, 12, 7))["status"], "awaiting_target_month")

    def test_approval_is_not_application(self):
        event = dict(source_id="electricity_rate_actions", approved_on="2026-10-01", effective_on="2026-11-15",
                     jurisdiction="test", provider="test", applies_to="residential", source_url="https://example.gov/order")
        get = lambda d: rate_events([event], event["source_id"], "2026-11", date(2026, 11, d))
        self.assertEqual(get(1)["status"], "no_verified_event")
        self.assertEqual(get(16)["events"], [event])

    def test_price_alert_needs_matching_coverage_and_prior_history(self):
        ref = "2026-11"
        days = {i: date.fromisoformat(shift(ref, i) + "-02") for i in range(-37, 2)}
        quotes = {}
        for i, day in days.items():
            for w in range(3):
                quotes[day + timedelta(weeks=w)] = 2 if i == 0 else 99 if i > 0 else 4
            if i < 0:
                quotes[day + timedelta(weeks=3)] = 99  # not comparable to the target's first three weeks
        obs = energy_obs(quotes, ref, date(2026, 11, 20))
        self.assertEqual(obs["prior_month_matched_weeks_pct"], -50)
        self.assertEqual(obs["market_screen"], {"baseline_months": 36, "direction": "down",
                                                "matched_through": "2026-11-16", "absolute_p90_pct": 0})
        self.assertEqual(obs["status"], "observed")
        stale = energy_obs(quotes, ref, date(2026, 12, 7))
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["observed_on"], "2026-11-16")
        self.assertIsNone(stale["market_screen"]["direction"])
        # Missing week 2 vetoes promotion.
        del quotes[date(2026, 11, 9)]
        self.assertIsNone(energy_obs(quotes, ref, date(2026, 11, 20))["market_screen"]["direction"])
        thin = {d: v for d, v in quotes.items() if d >= date(2026, 1, 1)}
        thin[date(2026, 11, 9)] = 2
        self.assertIsNone(energy_obs(thin, ref, date(2026, 11, 20))["market_screen"]["direction"])
        for w in range(3):
            quotes[days[0] + timedelta(weeks=w)] = 4
        self.assertIsNone(energy_obs(quotes, ref, date(2026, 11, 20))["market_screen"]["direction"])

    def test_promotes_real_alerts_ahead_of_ordinary_and_not_stale(self):
        rows = [
            {"id": "zori", "observation": {"status": "source_link_only"}},
            {"id": "eia_jet", "observation": {"status": "observed"}, "source_url": "https://www.eia.gov/"},
            {"id": "eia_gasoline", "observation": {"status": "observed", "market_screen": {"direction": "up"}},
             "source_url": "https://www.eia.gov/"},
            {"id": "electricity_rate_actions", "observation": {"status": "observed",
                "events": [{"source_url": "https://example.gov/order"}]}},
            {"id": "utility_gas_rate_actions", "observation": {"status": "no_verified_event"}},
        ]
        ref = "2026-11"
        alerts, ids = promotion(rows, ref, "2026-12-10")
        self.assertEqual(ids, ["eia_gasoline", "electricity_rate_actions", "eia_jet"])
        self.assertEqual([a["target_item_id"] for a in alerts], ["gasoline", "electricity"])
        self.assertEqual(alerts[0]["direction"], "up")
        self.assertEqual(alerts[1]["source_urls"], ["https://example.gov/order"])
        self.assertEqual(rows[3]["source_url"], "https://example.gov/order")
        rows[2]["observation"]["status"] = "stale"
        self.assertNotIn("eia_gasoline", promotion(rows, ref, "2026-12-10")[1])

    def test_hidden_zillow_and_one_eia_failure_do_not_block_other_source(self):
        def fake_fetch(url):
            if url == CALENDAR:
                return ("Schedule of Releases for the Consumer Price Index"
                        "<tr><th>November 2026</th><td>Dec. 10, 2026</td></tr>")
            self.assertNotEqual(url, ZORI_DATA)
            if url == "jet":
                raise OSError("upstream failure")
            sid, title = ENERGY["eia_gasoline"]
            return (f"{sid}w.xls {title} (Dollars per Gallon)"
                    "<tr><td class='B6'>2026-Nov</td><td class='B5'>11/30</td><td class='B3'>4.290</td></tr>")
        report = {"reference_period": "2026-10", "external_prices": [
            {"id": "zori"}, {"id": "eia_gasoline", "source_url": "gas"}, {"id": "eia_jet", "source_url": "jet"},
        ]}
        with patch("refresh_us_cpi_watch.build", return_value=report), \
             patch("refresh_us_cpi_watch.read_json", return_value={"orders": []}):
            result = refresh(date(2026, 12, 7), fetch=fake_fetch)
        self.assertEqual(result["briefing"]["news_ids"], ["eia_gasoline"])
        self.assertEqual(result["briefing"]["alerts"], [])
        self.assertEqual(result["external_prices"][2]["observation"]["status"], "source_unavailable")


class CalendarCrossCheck(unittest.TestCase):
    NYFED = ("<p>PREVIOUS MONTH January 2027 NEXT MONTH</p> Monday Tuesday Wednesday Thursday Friday 01 "
             "12 Trade balance (08:30) 13 NAR Sales (10:00) Consumer Price Index (08:30) 14 Initial Claims (08:30)")
    FRED = "Release Calendar Wednesday January 13, 2027 Updated 7:30 am Consumer Price Index Thursday February 11, 2027 Updated 7:30 am Consumer Price Index"

    def fetch(self, nyfed=None, fred=None):
        def get(url):
            page = nyfed if "newyorkfed" in url else fred if "stlouisfed" in url else None
            if page is None:
                raise OSError("403")
            return page
        return get

    def test_both_calendars_are_read(self):
        jan = date(2027, 1, 1)
        self.assertEqual((nyfed_cpi_day(self.NYFED, jan), fred_cpi_day(self.FRED, jan)), (date(2027, 1, 13), date(2027, 1, 13)))
        self.assertIsNone(nyfed_cpi_day(self.NYFED.replace("Consumer Price Index", ""), jan))
        self.assertEqual(confirm(date(2027, 1, 13), self.fetch(self.NYFED, self.FRED)), ["nyfed", "fred"])

    def test_another_day_is_an_error(self):
        with self.assertRaises(ValueError):
            confirm(date(2027, 1, 14), self.fetch(self.NYFED))

    def test_confirmed_date_outlives_the_review_and_an_unconfirmed_one_does_not(self):
        saved = {"source_url": "bls", "checked_on": "2026-11-01", "releases": {"2026-12": "2027-01-13"}}
        with patch("refresh_us_cpi_watch.read_json", return_value=saved):
            got = next_release(date(2027, 1, 4), True, self.fetch(self.NYFED))
            self.assertEqual(got[1:4], ("2026-12", date(2027, 1, 13), "confirmed:nyfed"))
            with self.assertRaises(ValueError):
                next_release(date(2027, 1, 4), True, self.fetch())
