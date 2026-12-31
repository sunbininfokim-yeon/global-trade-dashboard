import unittest
from datetime import datetime, timezone
from unittest.mock import patch
import port_weather as wx


class PortWeatherTest(unittest.TestCase):
    def test_joint_effect_and_period(self):
        self.assertEqual(wx.levels("other", 8, 9, 8000, 1.25, 5)[:2], (2, 1))
        self.assertEqual(wx.levels("other", 2, 4, 8000, 1.5, 10)[:2], (2, 0))
        self.assertEqual(wx.levels("other", 2, 4, 8000, 4, 8)[:2], (3, 0))
        self.assertEqual(wx.levels("other", 2, 24, 8000, 1, 7)[:2], (3, 3))

    def test_vostochny_general_water_and_shore_loader_only(self):
        self.assertEqual(wx.levels("port1374", 14, 16, 6000, 0.5, 7)[:2], (2, 2))
        self.assertEqual(wx.levels("port1374", 14.1, 16, 6000, 0.5, 7)[:2], (3, 2))
        self.assertEqual(wx.levels("port1374", 15.1, 16, 6000, 0.5, 7)[:2], (3, 3))
        self.assertEqual(wx.levels("port787", 15.1, 16, 6000, 0.5, 7)[:2], (2, 2))
        self.assertIn("berth_visibility", wx.levels("port1374", 5, 7, 925, 1, 6)[2])
        self.assertNotIn("berth_visibility", wx.levels("port1374", 5, 7, 926, 1, 6)[2])

    def test_missing_data_and_masked_grid(self):
        self.assertEqual(wx.levels("x", 3, 4, 8000, 0, 0)[:2], (None, 0))
        self.assertEqual(wx.levels("x", 3, 4, None, 1, 8)[:2], (None, 0))
        self.assertEqual(wx.levels("x", 3, None, 8000, 1, 8)[:2], (None, None))

    def test_units_and_locations(self):
        row = dict(
            latitude=40,
            longitude=120,
            utc_offset_seconds=0,
            hourly_units={"wave_height": "m", "wave_period": "s"},
            hourly={"time": [0, 3600], "wave_height": [-1, 1], "wave_period": [6, 6]},
        )
        self.assertIsNone(wx.grid(row, [120, 40], wx.SEA)[1][0][0])
        with self.assertRaises(ValueError):
            wx.grid(row, [121, 40], wx.SEA)
        row["hourly_units"]["wave_height"] = "ft"
        with self.assertRaises(ValueError):
            wx.grid(row, [120, 40], wx.SEA)

    def test_registry(self):
        sites = wx.sites()
        self.assertEqual(len(sites), 126)
        self.assertEqual(len({s["lane"] for s in sites.values() if s["lane"]}), 26)
        self.assertEqual(sites["port1374"]["lane"], "lane:RUS_PAC")
        self.assertNotIn("port1369", sites)

    def test_alignment_partial_failure_and_stale_fallback(self):
        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        start = int(now.timestamp())

        def fake(points, marine):
            units = wx.SEA if marine else wx.AIR
            # Different array offsets for air and sea must still match the UTC hour.
            ts = [start + 3600 * i for i in range(-int(marine), wx.HOURS)]
            return [
                dict(
                    latitude=y,
                    longitude=x + (2 if i == 1 else 0),
                    utc_offset_seconds=0,
                    hourly_units={k: v[0] for k, v in units.items()},
                    hourly=dict(
                        time=ts,
                        **{k: [1 if t == start else 4 for t in ts] for k in units},
                    ),
                )
                for i, (x, y) in enumerate(points)
            ]

        out = wx.collect(now, {}, fake)
        first, second = list(out["ports"])[:2]
        self.assertEqual(out["ports"][first]["hours"][0][:5], [1] * 5)
        self.assertGreaterEqual(len(out["ports"][first]["hours"]), 8 * 24 + wx.MAX_AGE)
        self.assertIsNotNone(out["ports"][first]["hours"][29 + 168 + 23][5])
        old = out["ports"][second]
        old.update(start=start - 86400, hours=[[0]])
        self.assertTrue(wx.collect(now, out, fake)["ports"][second]["fallback"])
        old["start"] = start - 30 * 3600
        self.assertEqual(wx.collect(now, out, fake)["ports"][second]["hours"], [])
        with patch.object(
            wx,
            "sites",
            return_value={
                first: {"point": [120, 40], "lane": "lane:X", "name": "test"}
            },
        ):
            with self.assertRaises(ValueError):
                wx.collect(now, {}, lambda pts, marine: [{}])


class EvidenceTests(unittest.TestCase):
    def test_terminal_rules(self):
        from port_limits_weather import LOCAL, assess

        def values(pid, wind=0, hs=1.7, vis=2500):
            return [assess(rule, [wind, 5, vis, hs, 7]) for _, _, rule in LOCAL[pid][3]]

        self.assertEqual(values("port955"), [3, 1])
        self.assertEqual(values("port955", hs=2), [3, 3])
        self.assertEqual(values("port955", hs=None), [None, None])
        self.assertEqual(values("port1266", vis=1000), [2, 0])
        self.assertEqual(values("port816", wind=16), [2, 0])

    def test_weekday_guard(self):
        from port_evidence import verified_report
        from datetime import timedelta

        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        ref = lambda d: d.strftime("%y%m%d") + "12/" + "A" * 16
        prior = [now - timedelta(weeks=i) for i in range(1, 5)]
        r = dict(
            day=str(now.date()),
            count=15,
            ref=ref(now),
            previous=[[str(d.date()), 10, ref(d)] for d in prior],
        )
        self.assertEqual(verified_report(r, now)["stats"]["label"], "정박 증가")
        self.assertIsNone(verified_report(dict(r, comparison=ref(now)), now)["stats"])
        r["previous"].pop()
        self.assertIsNone(verified_report(r, now)["stats"])
        r["previous"].append(r["previous"][0])
        with self.assertRaises(ValueError):
            verified_report(r, now)

    def test_issue_retention_and_sparse_calls(self):
        from port_evidence import capture, activity

        now = datetime(2026, 12, 28, tzinfo=timezone.utc)
        s = dict(
            start=int(now.timestamp()),
            point=[1, 1],
            hours=[[0] * 6 for _ in range(222)],
        )
        s["hours"][72][5] = None
        first = capture(s, {}, now)
        self.assertIsNone(first[0][3])
        self.assertEqual(first[0][-1], [0, 0])
        self.assertEqual(capture(s, dict(s, issues=first), now), first)
        self.assertEqual(capture(dict(s, fallback=True), {}, now), [])
        rows = [[3, 5, 5]] * 60 + [[0, 0, 0]]
        _, a = activity(dict(history=rows[:-9], weeks=rows[-9:]))
        self.assertEqual((a["count"], a["span"], a["calls"]["pct"]), (9, 4, -25))

    def test_intervals(self):
        from datetime import timedelta
        from port_evidence import portnet

        now = datetime(2026, 12, 1, tzinfo=timezone.utc)

        def stamp(h):
            return (now + timedelta(hours=h)).isoformat()

        calls = []

        def add(i, berth="01", stamp_h=-1, **times):
            calls.append(
                dict(
                    portToVisit="TEST",
                    portCallId=i,
                    imoLloyds=100 + i,
                    vesselTypeCode=60,
                    portCallTimestamp=stamp(stamp_h),
                    portAreaDetails=[
                        dict(
                            berthCode=berth,
                            berthName="Test",
                            portAreaCode="A",
                            **{k: stamp(t) for k, t in times.items()},
                        )
                    ],
                )
            )

        for i in range(1, 5):
            add(i, ata=-i * 48 - 24, atd=-i * 48)
        add(5, ata=-1, etd=80)
        add(6, eta=70)
        add(6, stamp_h=-2, eta=121)
        add(7, berth="02", eta=75)
        add(8, eta=168)
        add(9, eta=169)
        add(10, eta=-1)
        add(11, ata=-5, atd=-3)
        calls[-1]["portAreaDetails"].append(dict(ata=stamp(-2)))
        payload = dict(dataUpdatedTime=stamp(0), portCalls=calls)
        f = portnet(payload, now, {"TEST": "1"})["port1"]
        self.assertEqual([r["due"] for r in f["windows"]], [1, 2, 3])
        self.assertEqual(f["departures56"], 4)
        self.assertEqual(f["departures7"], 3)
        self.assertEqual(f["windows"][2]["matched"], 2)
        self.assertEqual(f["service"][0]["medianHours"], 24)
        self.assertEqual(len(f["overlaps"]), 1)
        payload["dataUpdatedTime"] = stamp(-40)
        with self.assertRaises(ValueError):
            portnet(payload, now, {"TEST": "1"})


class OperationsTest(unittest.TestCase):
    now = datetime(2026, 12, 28, 12, tzinfo=timezone.utc)

    def test_norm_swell_missing(self):
        from port_context import apply_context, percentile

        self.assertIsNone(percentile([5] * 604))
        self.assertEqual(percentile([5] * 605), 5)
        site = dict(
            norm=dict(wind=5.8, wave=0.5),
            hours=[
                [6, 8, 8000, 0.8, 6, 0, 0, [], [0]],
                [3, 8, 8000, 0.8, 6, 0, 0, [], [0]],
                [3, 8, 8000, None, None, None, 0, [], [0]],
            ],
            extra=dict(values=[3.5, 3.51, 4]),
        )
        apply_context("port1099", site)
        self.assertEqual([r[5] for r in site["hours"]], [1, 2, None])
        self.assertEqual(site["hours"][0][7], ["high_wind"])
        self.assertIn("swell", site["hours"][1][7])
        self.assertEqual(site["hours"][1][9], 3.51)

    def test_reports_walk_forward(self):
        from port_china import forecast, build
        from datetime import timedelta

        today = self.now.date()
        data = {today - timedelta(days=i): (10 if i % 2 else 30) for i in range(65)}
        out = forecast(data, today)
        self.assertEqual([r["day"] for r in out], [3, 5, 7])
        data[today + timedelta(days=1)] = 2000
        self.assertEqual(forecast(data, today), out)
        self.assertFalse(forecast(data, today + timedelta(days=5)))
        self.assertFalse(forecast(dict.fromkeys(data, 5), today))
        item = dict(
            scope="test",
            rows=[["2026-12-28", 8, 12, "26122815/" + "A" * 16]],
            conflicts={"2026-12-28": "26122815/" + "B" * 16},
        )
        self.assertNotIn("forecast", build("port154", item, self.now))
        item["rows"] *= 2
        with self.assertRaises(ValueError):
            build("port154", item, self.now)

    def test_official_shutdown_requires_flag(self):
        from port_baltic import winter

        current = self.now.isoformat()
        prop = dict(
            type="PORT",
            locodeList="FIRAA",
            restrictions=[],
            suspensions=[dict(startTime=current, portsClosed=b) for b in (False, True)],
        )
        prop["suspensions"].append(
            dict(
                startTime="2026-12-01T12:00Z",
                endTime="2026-12-04T12:00Z",
                portsClosed=True,
            )
        )
        feed = dict(lastUpdated=current, features=[dict(properties=prop)])
        events = winter(feed, self.now, {"FIRAA": "1079"})["port1079"]["events"]
        self.assertEqual([x["kind"] for x in events], ["suspension", "closed"])
        feed["lastUpdated"] = "2026-12-26T12:00Z"
        with self.assertRaises(ValueError):
            winter(feed, self.now, {})

    def test_ais_size_dedup_and_unknown(self):
        from port_baltic import radar

        t = self.now.timestamp() * 1000
        points = {"port1095": dict(point=[28.4, 59.68])}
        rows = [
            dict(
                mmsi=i,
                imo=1000000 + i,
                shipType=70,
                timestamp=t,
                destination="UST LUGA",
            )
            for i in range(4)
        ]

        def feature(i, age=0):
            return dict(
                mmsi=i,
                geometry=dict(coordinates=[28.45, 59.68]),
                properties=dict(timestampExternal=t - age, navStat=1, sog=0),
            )

        loc = dict(
            dataUpdatedTime=self.now.isoformat(),
            features=[
                feature(0),
                feature(0),
                feature(1),
                feature(2),
                feature(3, 3700000),
            ],
        )
        out = radar(
            dict(portCalls=[dict(vesselTypeCode=60, imoLloyds=1000001)]),
            loc,
            rows,
            self.now,
            points,
            {"1000000": [65000]},
            {},
        )["port1095"]
        self.assertEqual(out["anchor"], 2)
        self.assertEqual(out["buckets"], {"6.5~10만": 1, "미상": 1})
        self.assertEqual(out["unclassifiedAnchor"], 1)

    def test_cyclone_feed_age_and_end(self):
        from port_context import cyclones

        xml = """<rss xmlns:gdacs="http://www.gdacs.org" xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#">
        <channel><pubDate>Mon, 28 Dec 2026 11:30:00 GMT</pubDate><item>
        <gdacs:eventtype>TC</gdacs:eventtype><gdacs:iscurrent>true</gdacs:iscurrent>
        <gdacs:eventid>123</gdacs:eventid><gdacs:datemodified>Mon, 28 Dec 2026 11:00:00 GMT</gdacs:datemodified>
        <gdacs:fromdate>Mon, 28 Dec 2026 04:00:00 GMT</gdacs:fromdate>
        <gdacs:todate>Mon, 28 Dec 2026 15:00:00 GMT</gdacs:todate>
        <geo:lat>-20</geo:lat><geo:long>118</geo:long></item></channel></rss>"""
        ports = {"port955": dict(iso="AUS", point=[118, -20])}
        cyclones(xml, ports, self.now)
        self.assertEqual(len(ports["port955"]["cyclone"]["events"]), 1)
        cyclones(xml, ports, self.now.replace(hour=15))
        self.assertFalse(ports["port955"]["cyclone"]["events"])

    def test_verification_matches_once_without_future_or_conflicting_labels(self):
        from port_china import track
        from datetime import timedelta

        x = dict(
            as_of="2026-12-28",
            observed="2026-12-28",
            day=3,
            target="2026-12-31",
            estimate=34,
            n=20,
            mae=10,
            baseline=11,
        )
        report = dict(
            scope="exact terminal",
            day=x["observed"],
            count=32,
            forecast=[x, dict(x, as_of="2026-12-29", target="2027-01-01")],
        )
        initial = track(report, {}, self.now)
        self.assertEqual(len(initial["records"]), 1)
        self.assertFalse(initial["metrics"])
        rerun = track(dict(report, forecast=[dict(x, estimate=300)]), initial, self.now)
        self.assertEqual(initial, rerun)
        next_day = track(
            dict(report, day="2026-12-30", count=17),
            initial,
            self.now + timedelta(days=2),
        )
        self.assertFalse(next_day["metrics"])
        at = self.now + timedelta(days=3)
        outcome = dict(report, day=x["target"], count=30)
        scored = track(outcome, next_day, at)
        self.assertEqual(
            scored["metrics"],
            [dict(day=3, n=1, mae=4, baseline=2, through=x["target"])],
        )
        self.assertFalse(
            track(dict(outcome, comparison="other"), scored, at)["metrics"]
        )
        self.assertFalse(track(dict(outcome, scope="different"), scored, at)["records"])
        self.assertFalse(track(outcome, scored, at + timedelta(days=91))["records"])

    def test_baltic_registry_and_unambiguous_destinations(self):
        import port_baltic as b

        codes = b.destinations(b.FI)
        self.assertEqual(len(set(codes.values())), 27)
        self.assertTrue(all("port" + pid in wx.sites() for pid in set(codes.values())))
        self.assertEqual(codes["RULED"], b.WINTER["RUSTP"])
        self.assertEqual(codes["RUVYG"], "1376")
        self.assertNotIn("FIPOR", codes)
        self.assertNotIn("RULED>RUULU", codes)

    def test_other_ship_types_and_newest_position(self):
        from port_baltic import radar

        t = self.now.timestamp() * 1000
        ships = [
            dict(mmsi=i, imo=n, shipType=70, timestamp=t, destination="RU LED")
            for i, n in enumerate([9014755, 1027407, 1000000])
        ]

        def pos(i, lon=30.2, delay=0):
            return dict(
                mmsi=i,
                geometry=dict(coordinates=[lon, 59.9]),
                properties=dict(timestampExternal=t - delay, navStat=1, sog=0.1),
            )

        loc = dict(
            dataUpdatedTime=self.now.isoformat(),
            features=[pos(0), pos(1), pos(2, 26), pos(2, delay=500)],
        )
        p = {"port1150": dict(point=[30.1, 59.9])}
        data = radar({}, loc, ships, self.now, p, {"1027407": [64691]}, {})
        r = data["port1150"]
        self.assertEqual(
            (r["cargo"], r["anchor"], r["otherAnchor"], r["unclassifiedAnchor"]),
            (2, 1, 1, 0),
        )
        self.assertNotIn("mmsi", str(data))
        with self.assertRaises(ValueError):
            radar({}, loc, [], self.now, p, {}, {})

    def test_same_hour_only_no_missing_as_zero(self):
        from datetime import timedelta
        from port_evidence import compare_anchors

        def stamp(days, hours=0):
            return (self.now - timedelta(days=days, hours=hours)).isoformat()

        samples = [[stamp(i), 5] for i in range(1, 15)] + [
            [stamp(15, 5), 40],
            [stamp(1), 5],
        ]
        old = dict(aisSource=dict(code="ABC", samples=samples), point=[2, 3])

        def site(unclassified=0):
            return dict(
                aisSource=dict(code="ABC"),
                point=[2, 3],
                radar=dict(
                    at=stamp(0), anchor=12, bulk=14, unclassifiedAnchor=unclassified
                ),
            )

        current = site()
        compare_anchors(current, old, self.now)
        self.assertEqual(current["radar"]["stats"]["label"], "정박 증가")
        self.assertEqual(current["radar"]["stats"]["n"], 14)
        partial = site(1)
        compare_anchors(partial, old, self.now)
        self.assertNotIn("stats", partial["radar"])
        self.assertNotIn(stamp(0), str(partial["aisSource"]["samples"]))
        empty = site()
        del empty["radar"]
        compare_anchors(empty, old, self.now)
        self.assertEqual(empty["aisSource"]["samples"], partial["aisSource"]["samples"])

    def test_replay_does_not_train_on_target_or_issue_day(self):
        import port_china
        from datetime import timedelta

        last = self.now.date()
        series = {last - timedelta(days=i): 10 + i % 2 for i in range(32)}

        def probe(known, issue, inputs):
            self.assertTrue(all(d < issue for d in known))
            self.assertEqual(set(known), set(inputs))
            return [dict(day=3, estimate=10, low=10, high=11)]

        with patch.object(port_china, "forecast", side_effect=probe):
            results = port_china.replay(series, series)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["through"], str(last))
        self.assertEqual(results[0]["hits"], results[0]["n"])
        self.assertEqual(results[0]["n"], 9)


class PortMovementTest(unittest.TestCase):
    now = datetime(2026, 12, 28, 21, tzinfo=timezone.utc)

    def test_exact_call_pairs_and_summer_time(self):
        import port_movements as m

        header = [
            "Date & Time",
            "Expected",
            "ARR / DEP",
            "Vessel",
            "Vessel type",
            "Agent",
            "From",
            "To",
            "In port",
        ]

        def row(values):
            return "<tr>" + "".join("<td>" + v + "</td>" for v in values) + "</tr>"

        def move(name, entry, code="K4", kind="Bulk Carrier"):
            return row(
                [
                    "Tue 29 Dec<br>09:00" if entry else "Fri 01 Jan<br>09:00",
                    "N/A",
                    "Arrival" if entry else "Departure",
                    name,
                    kind,
                    "AG",
                    "Sea" if entry else "Dock (" + code + ")",
                    "Dock (" + code + ")" if entry else "Sea",
                    "No",
                ]
            )

        html = (
            row(header)
            + move("ONE", True) * 2
            + move("ONE", False)
            + move("TWO", True)
            + move("TWO", False)
            + move("THREE", True)
            + move("THREE", False, "K5")
            + move("TANK", True, kind="Tanker")
        )
        x = m.schedule(html, self.now)
        self.assertEqual(len(x["events"]), 6)
        self.assertEqual(x["events"][0][0], self.now.timestamp() + 3600)
        self.assertEqual(x["plans"], [dict(berth="K4", n=2, hours=72)])
        self.assertNotIn("ONE", str(x))
        with self.assertRaises(ValueError):
            m.schedule("no schedule", self.now)

    def test_rbct_scope_and_stale_fallback(self):
        import port_movements as m

        html = "SHIP MOVEMENTS AT THE RICHARDS BAY COAL TERMINAL – as at 11 December 2026 SHIPS IN PORT 301: ONE 302: 303: 304: 305: 306: TWO SHIPS DUE TO BERTH TODAY 302: THREE"
        prev = m.rbct(html, self.now)
        self.assertEqual(prev["listed"], ["301", "306"])
        with self.assertRaises(ValueError):
            m.rbct(html.replace("302:", ""), self.now)
        site = {"port1099": {}}
        with patch.object(m, "update", side_effect=ValueError):
            m.collect(site, {"port1099": dict(movements=prev)}, self.now)
        self.assertEqual(site["port1099"]["movements"], dict(prev, fallback=True))

    def test_turnover_and_flow(self):
        import port_movements as m
        from datetime import timedelta

        dwt = m.sizes(
            [
                dict(
                    vesselConstruction=dict(vesselTypeCode=60),
                    vesselDimensions=dict(deathWeight=70000),
                    imoLloyds=123,
                )
            ]
        )
        visits = [
            (
                None,
                self.now - timedelta(days=i),
                ("A", "1"),
                self.now - timedelta(days=i, hours=15),
                None,
                123,
            )
            for i in range(4)
        ]
        visits.append(
            (None, self.now, ("B", "1"), self.now - timedelta(days=1), None, 123)
        )
        visits.append(
            (None, self.now, ("A", "1"), self.now - timedelta(days=3), None, 99)
        )
        summary = m.turnover(visits, self.now, dwt)
        self.assertEqual(
            {x["size"]: x["n"] for x in summary}, {"전체": 5, "6.5~10만": 4}
        )
        self.assertEqual(summary[0]["hours"], 15)
        self.assertEqual(
            m.flow(dict(history=[[7]] * 3, weeks=[[7]] * 5 + [[14]] * 4)),
            dict(calls=56, daily=2, priorDaily=1),
        )


class GlobalActivityTests(unittest.TestCase):
    def test_backfill_unchanged_foreign_revision_once(self):
        import json
        import port_evidence as ev

        url = "https://data.humdata.org/a.csv"
        resource = dict(url=url, last_modified="same")
        record = dict(
            name="brazil-daily-port-activity-data-and-shipment-estimates",
            groups=[dict(name="bra")],
            resources=[resource],
        )
        calls = []

        def download(source, path):
            if source == ev.INDEX:
                path.write_text(json.dumps(dict(result=dict(results=[record]))))
            else:
                calls.append(source)

        previous = {
            "p": dict(iso="BRA", activity=dict(revision="same", end="2026-12-01"))
        }
        series = dict(
            history=[[7, 0, 0]] * 3,
            weeks=[[7, 0, 0]] * 9,
            daily=[1] * 35,
            end="2026-12-18",
        )
        now = datetime(2026, 12, 29, tzinfo=timezone.utc)
        with (
            patch.object(ev, "download", download),
            patch.object(ev, "parse", return_value={"p": series}),
            patch.object(ev, "activity", return_value=("test", None)),
        ):
            for _ in range(2):
                ports = {"p": dict(iso="BRA")}
                ev.weekly(ports, previous, now)
                previous = ports
        self.assertEqual(calls, [url])
        self.assertEqual(ports["p"]["activity"]["flow"]["calls"], 28)

    def test_v2_scope_revisions_and_excluded_pilot(self):
        from datetime import timedelta
        import port_visits as feed
        import port_evidence as ev

        now = feed.CUTOVER + timedelta(days=2)

        def stamp(h):
            return (now + timedelta(hours=h)).isoformat()

        base = dict(
            visitId="1",
            status="Expected to Arrive",
            portOfCall="FIKTK",
            vesselType="152",
            vesselId="1234567",
            eta=stamp(5),
            updateTime=stamp(-1),
            portAreaCode="A",
            berthCode="B",
            berthName="Berth B",
        )
        rows = [
            base,
            dict(base, status="Cancelled", updateTime=stamp(0)),
            dict(base, visitId="2", vesselType="1531"),
            dict(base, visitId="3", vesselType="1525"),
            dict(base, visitId="4", status="Departed", atd=stamp(-49)),
        ]
        payload = feed.normalize(rows, now)
        self.assertEqual([x["portCallId"] for x in payload["portCalls"]], ["3"])
        summary = ev.portnet(payload, now, ev.FI)["port597"]
        self.assertEqual(summary["windows"][0]["due"], 1)
        with self.assertRaises(ValueError):
            feed.normalize(rows, now + timedelta(days=2))


class RegionalTest(unittest.TestCase):
    now = datetime(2026, 12, 28, 23, tzinfo=timezone.utc)

    def test_western_bulk_filter_and_clock(self):
        import port_regional as p

        v = dict(
            portId="bunbury",
            vesselType="Bulk Carrier",
            status="At anchor",
            vesselImo="1234567",
            eta="2026-12-26T06:00:00",
            etd="2026-12-31T12:00:00",
            berthing="2026-12-30T10:00:00",
        )
        result = p.southern(
            [v, v, dict(v, vesselType="Tanker"), dict(v, portId="esperance")],
            "bunbury",
            self.now,
        )
        self.assertEqual(result["anchor"], 1)
        self.assertEqual(result["plans"], [1798596000])
        with self.assertRaises(ValueError):
            p.southern([v, dict(v, status="Due")], "bunbury", self.now)
        with self.assertRaises(ValueError):
            p.southern([dict(v, vesselType="Tanker")], "bunbury", self.now)

    def test_au_history_no_same_day_or_cross_time(self):
        from datetime import timedelta
        from port_evidence import compare_samples

        prior = dict(
            samples=[[(self.now - timedelta(days=d)).isoformat(), 4] for d in range(14)]
        )
        data = dict(anchor=9, at=self.now.isoformat())
        compare_samples(data, prior, data, self.now)
        self.assertNotIn("stats", data)
        self.assertEqual(len(data["samples"]), 14)
        prior["samples"].append(
            [(self.now - timedelta(days=14, hours=5)).isoformat(), 4]
        )
        compare_samples(data, prior, data, self.now)
        self.assertEqual(data["days"], 13)
        prior["samples"].append([(self.now - timedelta(days=15)).isoformat(), 4])
        compare_samples(data, prior, data, self.now)
        self.assertEqual(data["stats"]["label"], "정박 증가")

    def test_santos_midnight_and_reberthing(self):
        import port_regional as p

        def row(cells):
            return "<tr>" + "".join("<td>" + s + "</td>" for s in cells) + "</tr>"

        header = row([""] * 5 + ["IMO", "Carga", "Evento", "Viagem", "DUV"])
        item = row(
            [
                "28/12/2026",
                "19:00/01:00",
                "",
                "",
                "",
                "",
                "MILHO A GRANEL",
                "ATRACACAO",
                "",
                "45",
            ]
        )
        html = (
            header
            + item * 2
            + item.replace("ATRACACAO", "REATRACACAO").replace("45", "46")
        )
        self.assertEqual(
            p.santos(html, self.now)["windows"], [[1798495200, 1798516800, 1, 1]]
        )
        with self.assertRaises(ValueError):
            p.santos(html.replace("28/12", "23/12"), self.now)

    def test_indonesia_rollover_no_eta_or_identifiers(self):
        import port_regional as p
        import json

        calls = []

        def get(url):
            calls.append(url)
            rows = [
                dict(
                    nomor_pkk="PKK.LN.IDSGQ." + k,
                    pelabuhan_kode="IDSGQ",
                    ais_atd=t,
                    dwt="75000",
                )
                for k, t in [
                    ("1", "2026-12-29 12:00:00"),
                    ("2", None),
                    ("3", "2027-01-01 00:00:00"),
                ]
            ]
            return json.dumps(dict(recordsTotal=len(rows), data=rows))

        now = datetime(2026, 12, 31, 23, tzinfo=timezone.utc)
        d = p.indonesia("IDSGQ", now, get)
        # The departure sample spans two months; later calls read closed months for coal stays.
        self.assertEqual([c[-7:] for c in calls[:2]], ["2026/12", "2027/01"])
        self.assertTrue(all(c[-7:] < "2026/12" for c in calls[2:]))
        self.assertEqual(d["n"], 1)
        self.assertEqual(d["sizes"], {"6.5~10만": 1})
        self.assertNotIn("PKK", str(d))
        with self.assertRaises(ValueError):
            p.indonesia("IDBPN", now, get)

    def test_bulletin_dates_duplicate_and_failed_refresh(self):
        import port_regional as p

        html = (
            "Ships in Port (on berth): as at 11 December 2026 A, B "
            "Ships at the Inner Anchorage: as at 11 December 2026 C, C Ships at the OPL: Nil"
        )
        item = p.africa("saldanha", html, self.now)
        self.assertEqual((item["day"], item["anchor"]), ("2026-12-11", 1))
        with self.assertRaises(ValueError):
            p.africa("saldanha", html.replace("2026", "2027"), self.now)
        old = dict(item, at="2026-12-11T08:00:00Z")
        ports = {"port1133": {}}
        with patch.object(p, "bulletin", return_value=dict(item, day="2026-12-10")):
            p.collect(ports, {"port1133": dict(regional=old)}, self.now)
        self.assertEqual(ports["port1133"]["regional"], dict(old, fallback=True))

    def test_ice_links_only(self):
        import port_regional as p

        html = "".join(
            f'<a href="/wp-content/getinfo/vanino/2026/12/ICESTATE-{d}122026.pdf">ice</a>'
            for d in (25, 28, 31)
        )
        result = p.vanino(html, self.now)
        self.assertEqual(result, dict(day="2026-12-28", kind="ice", url=p.RU))


class LineupIntegrationTest(unittest.TestCase):
    now = datetime(2026, 12, 29, 0, 25, tzinfo=timezone.utc)

    @staticmethod
    def html(rows):
        return "".join(
            "<tr>" + "".join("<td>" + col + "</td>" for col in row) + "</tr>"
            for row in rows
        )

    def appa(self):
        head = [
            "",
            "Programação",
            "DUV",
            "Berço",
            "Embarcação",
            "IMO",
            "LOA",
            "DWT",
            "Mercadoria",
        ]

        def ship(n, arrived, berth=""):
            return [
                str(n),
                "1",
                "1",
                str(200 + n),
                "PRIVATE",
                str(9000000 + n),
                "200",
                "72.000,00",
                "SOJA",
                berth,
                arrived,
            ]

        return self.html(
            [
                ["PARANAGUÁ E ANTONINA", "Período selecionado: 28/12/2026 21:11"],
                ["ATRACADOS"],
                head + ["Atracação", "Chegada"],
                *[ship(n, "21/12/2026 18:00", "23/12/2026 06:00") for n in (1, 2, 3)],
                ["PROGRAMADOS"],
                ["AO LARGO"],
                head + ["ETA", "Chegada"],
                ship(2, "21/12/2026 21:11"),
                ship(4, "21/12/2026 21:11"),
                ship(4, "21/12/2026 21:11"),
                ship(5, "23/12/2026 21:11"),
                ship(6, "27/12/2026 21:11"),
                ship(7, "", "21/12/2026 00:00"),
                ["ESPERADOS"],
            ]
        )

    def test_lineup_to_audit_and_fallback(self):
        import port_lineups as ln, port_evidence as e
        import json

        ports = {"port885": {"hours": []}}
        with patch.object(ln, "fetch", return_value=self.appa()):
            ln.collect(ports, {}, self.now, e.compare_samples)
        item = ports["port885"]["lineup"]
        self.assertEqual(
            (item["offshore"], item["anchor"], item["timed"], item["over7"]),
            (4, 4, 3, 1),
        )
        self.assertEqual(item["arrivalToBerth"], 1.5)
        self.assertEqual(item["daysOffshore"], 5)
        self.assertEqual(item["sizes"], {"6.5~10만": 4})
        self.assertNotIn("PRIVATE", json.dumps(item))
        self.assertNotIn("900000", json.dumps(item))
        result = {"ports": ports}
        e.audit(result, self.now)
        self.assertEqual(result["audit"]["feeds"]["lineup"]["live"], 1)
        next_run = {"port885": {"hours": []}}
        with patch.object(
            ln, "fetch", return_value=self.appa().replace("Chegada", "unknown")
        ):
            ln.collect(next_run, ports, self.now, e.compare_samples)
        self.assertEqual(next_run["port885"]["lineup"], dict(item, fallback=True))
        failed = {"ports": next_run}
        e.audit(failed, self.now)
        self.assertEqual(failed["audit"]["feeds"]["lineup"]["failed"], 1)
        item["over7"] = 10
        with self.assertRaises(ValueError):
            e.audit(result, self.now)

    def test_invalid_report_dates(self):
        from port_lineups import appa

        for day in ("25", "29"):
            with self.assertRaises(ValueError):
                appa(self.appa().replace("28/12", day + "/12"), self.now)

    def test_santos_filters_and_stale(self):
        from port_lineups import santos

        head = ["Navio Ship", "", "", "", "Cheg/Arrival d/m/y", "", "", "", "Tipo Type"]
        row = [
            "PRIVATE",
            "",
            "",
            "",
            "28/12/2026 17:00:00",
            "",
            "",
            "",
            "SOJA A GRANEL",
        ] + [""] * 5
        html = self.html([head, row, row, row]).replace("PRIVATE", "A", 1)
        data = santos(html, self.now)
        self.assertEqual((data["anchor"], data["timed"]), (2, 2))
        self.assertIsNone(data["daysOffshore"])
        for h in [
            html.replace("28/12", "25/12"),
            html.replace("SOJA A GRANEL", "OLEO DIESEL"),
        ]:
            with self.assertRaises(ValueError):
                santos(h, self.now)

    def test_wave_replacement_requires_reviewed_grid_and_valid_period(self):
        start = int(self.now.timestamp()) // 3600 * 3600

        def grid(height, period, lon=127.75):
            return dict(
                latitude=34.83,
                longitude=lon,
                utc_offset_seconds=0,
                hourly_units={"wave_height": "m", "wave_period": "s"},
                hourly=dict(
                    time=[start + i * 3600 for i in range(6)],
                    wave_height=[height] * 6,
                    wave_period=[period] * 6,
                ),
            )

        def run(alt, initial=None, pid="port432"):
            s = {"point": [127.72, 34.88]}
            sea = [initial or grid(None, None)]

            def fetch(pts, marine, model):
                self.assertEqual(model, "meteofrance_wave")
                return [alt]

            wx.fill_coastal({pid: s}, sea, start, fetch)
            return s.get("waveModel")

        good = grid(1.5, 6)
        self.assertEqual(run(good), wx.MFWAM)
        self.assertIsNone(run(grid(1, 0)))
        self.assertIsNone(run(grid(1, 5, 128)))
        self.assertIsNone(run(good, grid(0, 0)))
        self.assertIsNone(run(good, pid="port517"))
        self.assertIsNone(run(good, good))


class CoverageTest(unittest.TestCase):
    now = datetime(2026, 12, 29, 1, tzinfo=timezone.utc)

    def test_station_fallback_range_and_age(self):
        import json
        import port_coverage as c

        ports = {"port955": dict(point=[118.6, -20.3], hours=[])}
        r = dict(
            icaoId="YPPD",
            obsTime=int(self.now.timestamp()),
            lon=118.61,
            lat=-20.3,
            wspd=10,
            visib="6+",
        )
        for changes in [
            {},
            {"obsTime": r["obsTime"] - 7200},
            {"lon": 120},
            {"wspd": -1},
        ]:
            with patch.object(
                c, "get", side_effect=[OSError(), json.dumps([dict(r, **changes)])]
            ):
                c.observe(ports, self.now)
            if changes:
                self.assertNotIn("station", ports["port955"])
            else:
                item = ports["port955"]["station"]
                self.assertTrue(item["backup"] and item["lowerBound"])
                self.assertEqual((item["wind"], item["visibilityKm"]), (5.1, 9.7))

    def test_status_history(self):
        import port_coverage as c

        s = dict(
            iso="ZAF",
            hours=[],
            activityCheck="direct",
            activity={"end": "2026-12-18"},
            regional={
                "kind": "durban",
                "day": "2026-12-11",
                "at": self.now.isoformat(),
            },
        )
        ports = {"port311": s}
        c.coverage(ports, {}, self.now)
        self.assertEqual(s["coverage"]["history"], [["2026-12-29", 0, 1, 0]])
        s["regional"]["day"] = "2026-12-29"
        s["activityCheck"] = "failed"
        c.coverage(ports, ports, self.now)
        self.assertEqual(s["coverage"]["history"], [["2026-12-29", 0, 0, 1]])

    def test_catalog_failure_recovers_country(self):
        import port_evidence as e, json

        slug = "china-daily-port-activity-data-and-shipment-estimates"

        def get(url, path):
            if url == e.INDEX:
                raise ValueError()
            self.assertTrue(url.endswith(slug))
            path.write_text(
                json.dumps(
                    dict(
                        result=dict(
                            name=slug,
                            groups=[dict(name="chn")],
                            resources=[
                                dict(
                                    url="https://data.humdata.org/test.csv",
                                    last_modified="r",
                                )
                            ],
                        )
                    )
                )
            )

        old = {
            "port154": dict(
                iso="CHN",
                activity=dict(revision="r", flow={}, daily=[], end="2026-12-18"),
            )
        }
        ports = {"port154": dict(iso="CHN")}
        with patch.object(e, "download", side_effect=get):
            e.weekly(ports, old, self.now)
        self.assertEqual(ports["port154"]["activityCheck"], "direct")
        self.assertEqual(ports["port154"]["activity"]["end"], "2026-12-18")

    def test_geraldton_status_separation(self):
        from port_regional import geraldton

        header = b"HTTP/2 200\r\nLast-Modified: Tue, 29 Dec 2026 00:45:22 GMT\r\n\r\n"
        row = b"NAME,9000001,,,,,,Iron Ore(60000t),,AT_ANCHOR,220\n"
        data = geraldton(
            header + row + row + row.replace(b"AT_ANCHOR", b"SHIP_LIST"), self.now
        )
        self.assertEqual((data["anchor"], data["ore"], data["inside"]), (1, 1, 0))
        with self.assertRaises(ValueError):
            geraldton(header + row + row.replace(b"AT_ANCHOR", b"IN_PORT"), self.now)
        with self.assertRaises(ValueError):
            geraldton(header.replace(b"29 Dec", b"20 Dec") + row, self.now)


class QueueTest(unittest.TestCase):
    today = "2026-12-29"

    def test_durban_board_is_independent_and_stale_totals_are_withheld(self):
        import port_regional as r, port_queue as q

        now = datetime(2026, 12, 29, 11, tzinfo=timezone.utc)
        board = """Durban 17 at anchor · 34 at the quay · 15 moving
        Cape Town 3 at anchor · 20 at the quay · 3 moving
        Latest report 6 days ago AIS, 92 ships heard"""
        old = r.durban_sample(board, now)
        self.assertEqual(old["ageMinutes"], 8640)
        self.assertNotIn("anchored", old)
        fresh = r.durban_sample(board.replace("6 days", "19 min"), now)
        self.assertEqual(fresh["anchored"], 17)
        self.assertIsNone(q.facts("port311", {"durbanSample": fresh}, now))
        for bad in ("92 ships", "Durban", "6 days"):
            with self.assertRaises(ValueError):
                r.durban_sample(board.replace(bad, "?"), now)

    def test_registry_size_and_class_disagreements(self):
        import port_baltic as b, port_movements as m

        def row(code, weight):
            return dict(
                imoLloyds=1234567,
                vesselConstruction=dict(vesselTypeCode=code),
                vesselDimensions=dict(deathWeight=weight),
            )

        self.assertEqual(m.sizes([row(60, 54000), row(50, 54000)]), {})
        self.assertEqual(m.sizes([row(60, 54000), row(60, 58000)]), {})
        sizes = m.sizes([row(60, 54000)])
        self.assertEqual(b.merge_sizes({}, sizes)["1234567"], [54000])
        self.assertEqual(b.merge_sizes({"1234567": [58000]}, sizes)["1234567"], [None])

    def test_paired_adjustment_does_not_count_old_trials_as_misses(self):
        import port_queue as q

        def score(y, t):
            return dict(
                actual=y,
                cuts=[2, 5, 8, 12],
                estimate=6,
                base=8,
                trial=dict(version=1, scheduled=t),
            )

        rows = [
            score(15, dict(alarm=True)),
            score(3, dict(alarm=True, adjusted=False)),
            score(9, dict(alarm=False, adjusted=False)),
        ]
        result = q.port_alerts.evaluate_alerts(rows)["scheduled"]
        self.assertEqual(result["n"], 3)
        adj = result["adjusted"]
        self.assertEqual((adj["n"], adj["cost"], adj["original"]["cost"]), (2, 3, 4))
        self.assertEqual(adj["original"]["confirmed"], 0)
        self.assertEqual(result["confirmed"], 1)
        rows[1]["scheduleExcluded"] = True
        self.assertEqual(
            q.port_alerts.evaluate_alerts(rows)["scheduled"]["adjusted"]["n"], 1
        )

    def test_earlier_port_authority_archive_scored_separately(self):
        import json, port_queue as q, port_bulletins as b
        from pathlib import Path

        earlier = json.loads(
            (Path(__file__).parent / "fixtures/paradip_jun_sep_2026.json").read_text()
        )
        training = json.loads(q.SEED.read_text())["port883"]
        series = {d: n for d, n, e, url in earlier}
        eta = {d: e for d, n, e, url in earlier if e is not None}
        self.assertEqual(len(series), 81)
        self.assertLess(max(series), min(d for d, n, url in training))
        self.assertTrue(all(b.DTR.fullmatch(url) for d, n, e, url in earlier))
        rows = q.replay_records(series, eta)
        self.assertEqual(len(rows), 135)
        for row in rows:
            past = {k: v for k, v in series.items() if k <= row["observed"]}
            self.assertEqual(row["trial"], q.port_alerts.analogs(past, row, eta))
        result = q.port_alerts.evaluate_alerts(rows)["scheduled"]
        a = result["adjusted"]
        self.assertEqual((result["false"], a["false"]), (17, 4))
        self.assertEqual((result["confirmed"], a["confirmed"]), (5, 1))
        self.assertEqual((result["cost"], a["cost"], a["silent"]), (61, 62, 61))

    def test_jump_followup_frozen_cut_late_or_corrected_report(self):
        import port_queue as q

        seed = [[q.shift(self.today, -i), 2 + i % 7, "ref"] for i in range(1, 50)]

        def run(old, day, obs):
            return q.evaluate(
                {"bulletin": True}, {"queue": old}, "same", day, True, obs, seed, day
            )

        first = run({}, self.today, [[self.today, 16]])
        self.assertEqual(len(first["jumps"]), 1)
        self.assertNotIn("actual", first["jumps"][0])
        self.assertEqual(
            run(first, self.today, [[self.today, 16]])["jumps"], first["jumps"]
        )
        day = q.shift(self.today, 2)
        skipped = run(first, day, [[day, 13]])
        self.assertNotIn("actual", skipped["jumps"][0])
        target = q.shift(self.today, 1)
        late = run(skipped, day, [[target, 10]])
        item = late["jumps"][0]
        self.assertEqual(
            (item["checked"], item["actual"], item["busy"]), (day, 10, first["cuts"][2])
        )
        self.assertTrue(run(late, day, [[target, 5]])["jumps"][0]["excluded"])
        self.assertTrue(
            run(late, day, [[q.shift(self.today, -1), 12]])["jumps"][0]["excluded"]
        )
        self.assertFalse(late["metrics"])

    def test_jump_needs_adjacent_observations_and_watch_level(self):
        import port_alerts as a, port_queue as q

        rows = {q.shift(self.today, -i): 4 + i % 5 for i in range(1, 41)}
        rows[self.today] = 16
        self.assertEqual(a.jump(rows, self.today, [3, 9, 12, 15])["delta"], 11)
        self.assertIsNone(a.jump(rows, self.today, [3, 17, 18, 19]))
        rows.pop(q.shift(self.today, -1))
        self.assertIsNone(a.jump(rows, self.today, [3, 9, 12, 15]))

    def test_risk_cost_coverage_and_different_penalties(self):
        import port_queue as q

        rows = [
            dict(
                h=3,
                target="2026-12-20",
                base=5,
                actual=y,
                estimate=x,
                cuts=[1, 3, 5, 8],
            )
            for x, y in [(2, 8), (2, 5), (6, 3), (6, 7)]
        ]
        rows += [dict(h=3, target=d) for d in ("2026-12-23", self.today, "2027-01-01")]
        m = q.metrics(rows, self.today)[0]
        self.assertEqual(
            [m[k] for k in ("cost", "false", "severeMissed", "missing")], [9, 1, 1, 1]
        )
        self.assertEqual([m["persistence"], m["silent"]], [1, 11])
        good = dict(
            n=32,
            graded=32,
            missing=8,
            hits=21,
            mae=1,
            baseline=2,
            confirmed=5,
            missed=1,
            alarms=7,
            cost=5,
            silent=18,
            persistence=8,
        )
        self.assertTrue(q.publishable(good))
        for change in (
            dict(missing=9),
            dict(cost=8),
            dict(silent=5),
            dict(confirmed=1),
        ):
            self.assertFalse(q.publishable(dict(good, **change)))

    def test_trial_no_future_leak_and_no_reissue(self):
        import port_queue as q

        series = {q.shift(self.today, -i): i % 10 for i in range(50)}
        arrivals = {d: n + 1 for d, n in series.items()}

        def run(old, today, schedule):
            return q.evaluate(
                {},
                {"queue": old},
                "sample",
                self.today,
                True,
                list(series.items()),
                [],
                today,
                schedule,
            )

        first = run({}, self.today, arrivals)
        r = first["records"][0]
        self.assertIn("scheduled", r["trial"])
        self.assertEqual(run(first, self.today, arrivals), first)
        series[r["target"]] = 100
        arrivals[r["target"]] = 100
        later = run(first, r["target"], arrivals)
        self.assertEqual(r["trial"], later["records"][0]["trial"])
        self.assertEqual(r["trial"], q.port_alerts.analogs(series, r, arrivals))
        self.assertFalse(first["metrics"])
        self.assertEqual(later["metrics"][0]["trials"]["scheduled"]["n"], 1)
        self.assertFalse(later["outlook"])
        corrected = dict(later["records"][0], scheduleExcluded=True)
        self.assertEqual(set(q.metrics([corrected])[0]["trials"]), {"counts"})

    def test_scheduled_arrivals_and_replay(self):
        import json, port_bulletins as b, port_queue as q

        section = """C. EXPECTED VESSSEL
29-Dec-2026
1 MV. ONE 150.00 D 125 29-12 1215
2 MT. TWO 150.00 D 100 29-12 1230
01-Jan-2027
3 MV. THREE 240.00 D 10 01-01 0500
D. BERTHING MOVEMENTS"""
        self.assertEqual(b.expected_mv(section, datetime(2026, 12, 29).date()), 1)
        for invalid in ("2 MT.", "01-01", "D. BERTHING"):
            self.assertIsNone(
                b.expected_mv(
                    section.replace(invalid, "X"), datetime(2026, 12, 29).date()
                )
            )
        eta = json.loads(q.SEED.with_name("paradip_expected.json").read_text())
        obs = {d: n for d, n, url in json.loads(q.SEED.read_text())["port883"]}
        self.assertTrue(eta.keys() <= obs.keys())
        records = q.replay_records(obs, eta)
        for r in records:
            cutoff = r["observed"]
            limited = lambda x: {k: v for k, v in x.items() if k <= cutoff}
            self.assertEqual(
                r.get("trial"), q.port_alerts.analogs(limited(obs), r, limited(eta))
            )
        for m in q.metrics(records):
            a = m["trials"]["scheduled"]
            self.assertLessEqual(a["n"], m["n"])
            self.assertEqual(
                a["cost"], a["false"] + 3 * a["missed"] + 2 * a["severeMissed"]
            )

    def test_suspect_flow_does_not_remove_anchorage_count(self):
        import port_china as c

        row = dict(
            scope="coal",
            rows=[
                ["2026-12-28", 8, 14.6, "26122817/D6F86BE7609BAB1C"],
                [self.today, 16, 27, "26122910/23F64EA4FA74051C"],
            ],
            supply={
                "2026-12-28": {"stock": 565},
                self.today: {"inbound": 226, "stock": 564},
            },
        )
        result = c.build("port1195", row, datetime(2026, 12, 29, tzinfo=timezone.utc))
        self.assertTrue(result["inboundReview"])
        self.assertNotIn("inbound", result["flow"])
        self.assertEqual(result["count"], 16)
        self.assertEqual(row["supply"][self.today]["inbound"], 226)

    def test_scale_minimum_and_ties(self):
        from port_queue import thresholds, level

        self.assertIsNone(thresholds(list(range(29))))
        self.assertIsNone(thresholds([1] * 60))
        cuts = thresholds(list(range(1, 41)))
        self.assertEqual(cuts, [8, 29, 35, 39])
        self.assertEqual([level(n, cuts) for n in (6, 14, 29, 35, 39)], [1, 2, 3, 4, 5])

    def test_frozen_prospective_book_and_late_reports(self):
        from port_queue import evaluate, shift

        seed = [[shift(self.today, -n), n % 11, "ref"] for n in range(1, 45)]

        def run(prev, when, observations, scope="seat", active=True):
            return evaluate(
                {"bulletin": True},
                {"queue": prev},
                scope,
                when,
                active,
                observations,
                seed,
                when,
            )

        first = run({}, self.today, [[self.today, 11]])
        self.assertEqual(len(first["records"]), 3)
        self.assertEqual(first["metrics"], [])
        second = run(first, self.today, [[self.today, 11]])
        self.assertEqual(first, second)
        target = shift(self.today, 3)
        late = shift(self.today, 4)
        third = run(second, late, [[late, 7]])
        self.assertEqual(third["metrics"], [])
        matched = run(third, late, [[target, 9], [late, 7]])
        issue = matched["records"][0]
        self.assertEqual((issue["actual"], issue["checked"]), (9, late))
        self.assertEqual(issue["cuts"], first["cuts"])
        self.assertEqual(matched["metrics"][0]["n"], 1)
        self.assertEqual(matched["outlook"], [])
        self.assertEqual(matched, run(matched, late, [[late, 7]]))
        corrected = run(matched, late, [[target, 8], [late, 7]])
        self.assertTrue(corrected["records"][0]["excluded"])
        self.assertEqual(corrected["metrics"], [])
        other = run(first, late, [], scope="new", active=False)
        self.assertFalse(other["records"])
        self.assertIsNone(other["grade"])

    def test_event_hits_misses_and_persistence(self):
        from port_queue import metrics

        rows = [
            dict(
                h=3, base=2, estimate=n, actual=a, cuts=[1, 4, 6, 8], target=self.today
            )
            for n, a in [(6, 7), (7, 3), (3, 6)]
        ]
        m = metrics(rows)[0]
        self.assertEqual((m["alarms"], m["confirmed"], m["missed"]), (2, 1, 1))
        self.assertEqual((m["hits"], m["direction"]), (1, 3))
        self.assertEqual((m["mae"], m["baseline"]), (2.67, 3.33))

    def test_no_future_or_conflicting_input(self):
        import port_queue as q
        import json

        seed = json.loads(q.SEED.read_text())
        now = datetime(2026, 12, 29, 1, tzinfo=timezone.utc)
        site = {
            "report": dict(
                scope="test", day="2026-12-28", count=999, comparison="conflict"
            )
        }
        feed = q.facts("port154", site, now)
        x = q.evaluate(site, {}, *feed, seed["port154"], self.today)
        self.assertIsNone(x["grade"])
        self.assertFalse(x["records"])
        self.assertNotIn("2026-12-28", dict(x["samples"]))
        self.assertFalse(x["live"])

    def test_public_bulletin_parsing(self):
        import port_bulletins as b

        text = """PARADIP PORT AUTHORITY
A. WORKING VESSELS AS ON 25-12-2026 AT 0600 HRS
B. VESSELS WAITING AT ANCHORAGE
1 MV. FIRST ICT/R 222.10 36.00 11.00 C.COAL D 70000 NAME
2 MV. SECOND NR 166.30 22.00 11.00 ORE L 12000 NAME
1 MT. OTHER R 120.00 24.00 10.00 OIL L 5000 NAME
C. EXPECTED VESSELS"""
        result = b.paradip(text)
        self.assertEqual((result["anchor"], result["ready"], result["coal"]), (2, 1, 1))
        self.assertNotIn("FIRST", str(result))
        with self.assertRaises(ValueError):
            b.paradip(text.replace(" NR ", " UNKNOWN "))
        ar = b.bahia(
            "Bahía Blanca POSICION DE BUQUES 28-12-2026 BUQUES EN FONDEADERO\n20/12/2026 08:20 TRIGO Fond. Exterior\nMOVIMIENTOS PREVISTOS"
        )
        self.assertEqual((ar["anchor"], ar["grain"]), (1, 1))
        ca = b.sept(
            "CED0147 2026-12-28 SHIP DOCK BERTH\n02-janv 01:00 X 1C 450\n04-janv 00:00 Y 1C 100\n1. Minerai de fer"
        )
        self.assertEqual(ca["ore"], 1)

    def test_archive_links_and_replay_are_separate(self):
        import json, port_queue as q, port_bulletins as b

        archive = json.loads(q.SEED.read_text())["port883"]
        self.assertEqual(len({d for d, n, url in archive}), len(archive))
        self.assertTrue(all(b.DTR.fullmatch(url) and n >= 0 for d, n, url in archive))
        r = q.evaluate(
            {}, {}, "scope", archive[-1][0], False, [], archive, "2026-12-29"
        )
        self.assertEqual([m["h"] for m in r["replay"]], [3, 5, 7])
        self.assertFalse(r["records"])
        self.assertFalse(r["metrics"])
        self.assertIsNone(r["grade"])

    def test_daily_ingestion_matches_historical_replay(self):
        import json
        import port_queue as q

        # Feed a single daily report at a time. The engine never sees later rows.
        archive = json.loads(q.SEED.read_text())["port883"]
        book = {}
        for d, n, _ in archive:
            book = q.evaluate(
                {"bulletin": True},
                {"queue": book},
                "paradip",
                d,
                True,
                [[d, n]],
                [],
                q.shift(d, 1),
            )
        self.assertEqual(book["metrics"], book["replay"])
        self.assertTrue(sum(m["missed"] for m in book["metrics"]) > 0)
        self.assertFalse(book["outlook"])

    def test_sept_iles_timeout_uses_linked_pdf_only(self):
        import subprocess
        import port_bulletins as b

        with (
            patch.object(
                b,
                "download_pdf",
                side_effect=[subprocess.CalledProcessError(28, "curl"), b"%PDF"],
            ) as get,
            patch.object(b.subprocess, "check_output", return_value=b"ok"),
        ):
            self.assertEqual(b.read(b.SEPT, ""), "ok")
            self.assertEqual(
                [x.args[0] for x in get.call_args_list], [b.SEPT, b.SEPT_PDF]
            )
        with patch.object(
            b, "download_pdf", side_effect=subprocess.CalledProcessError(22, "curl")
        ) as get:
            with self.assertRaises(subprocess.CalledProcessError):
                b.read(b.SEPT, "")
            self.assertEqual(get.call_count, 1)


class SolIntegrationTest(unittest.TestCase):
    def test_crossover_history_is_not_a_live_visit(self):
        import port_visits as f
        from datetime import timedelta

        pre = (f.CUTOVER - timedelta(minutes=30)).isoformat()
        post = f.CUTOVER + timedelta(hours=5)
        old = dict(
            at=pre,
            issued=pre,
            departures56=9,
            turnover=[{"n": 5}],
            windows=[{"due": 5}],
            overlaps=[1],
        )
        site = {}
        f.retain_reference(site, dict(portnet=old), f.CUTOVER)
        self.assertEqual(
            set(site["visitReference"]), {"at", "issued", "turnover", "departures56"}
        )
        latest = {}
        f.retain_reference(latest, site, post)
        self.assertEqual(latest, site)
        f.retain_reference(latest, site, post + timedelta(days=170))
        self.assertFalse(latest)
        row = dict(
            updateTime=post.isoformat(),
            visitId="a",
            portOfCall="FIKTK",
            status="Departed",
            vesselType="152",
            ata=pre,
            atd=post.isoformat(),
        )
        r = f.normalize([row, row], post)["portCalls"]
        self.assertEqual(len(r), 1)
        self.assertIsNone(r[0]["portAreaDetails"][0]["ata"])
        self.assertFalse(
            f.normalize([dict(row, atd=(post + timedelta(hours=1)).isoformat())], post)[
                "portCalls"
            ]
        )
        with self.assertRaises(ValueError):
            f.normalize([dict(row, updateTime=pre)], post)
        with self.assertRaises(ValueError):
            f.visits(lambda _: [], post)

    def test_close_of_service_day(self):
        from port_bulletins import service_day
        from datetime import date

        text = """CB-1 MV. EXAMPLE 04:00 05:00 06:00 F
31-12 31-12 01-01
CB-2 MV. EXAMPLE 04:00 05:00 06:00 F
31-12 31-12 01-01
CB-2 MV. SECOND 04:00 05:00 06:00 F
31-12 31-12 31-12
CB-2 MT. OIL 04:00 05:00 06:01 F
31-12 31-12 31-12
DAYS VESSEL BERTHED :: DT:31.12.26 :: 2 |
DAYS VESSEL SAILOFF :: DT:31.12.26 :: 0 |
B. VESSELS WAITING
D. BERTHING MOVEMENTS"""
        day = date(2027, 1, 1)
        result = service_day(text, day)
        self.assertEqual(
            (result["mv"], result["ambiguous"], result["departures"]), (1, 1, 0)
        )
        self.assertFalse(result["codes"])
        self.assertNotIn("EXAMPLE", str(result))
        self.assertIsNone(service_day(text.replace(":: 2 |", ":: 1 |"), day)["mv"])
        self.assertIsNone(service_day("", day)["mv"])
        zero = service_day("DAYS VESSEL BERTHED :: DT:31.12.26 :: 0 |", day)
        self.assertEqual(zero["mv"], 0)

    def test_same_day_latest_does_not_change_cuts_or_issued_estimates(self):
        import port_queue as q

        d = "2026-12-29"
        seed = [[q.shift(d, -i), i % 12, "ref"] for i in range(1, 50)]

        def run(old, n, t):
            return q.evaluate(
                {"regional": {"anchor": n, "at": t}},
                {"queue": old},
                "x",
                d,
                True,
                [[d, n]],
                seed,
                d,
            )

        first = run({}, 4, "2026-12-29T00:00:00Z")
        next_ = run(first, 5, "2026-12-29T09:00:00Z")
        self.assertEqual(next_["latest"]["count"], 5)
        self.assertEqual(first["fixedAt"], next_["fixedAt"])
        self.assertEqual(next_["count"], 4)
        self.assertEqual(first["records"], next_["records"])
        first.pop("fixedAt")
        self.assertIsNone(run(first, 5, "2026-12-29T09:00:00Z")["fixedAt"])

    def test_shadow_replay_same_predictions_when_future_removed(self):
        import port_queue as q, port_service as s, json

        rows = json.loads(q.SEED.with_name("paradip_service.json").read_text())
        counts = {d: n for d, n, u in json.loads(q.SEED.read_text())["port883"]}
        eta = json.loads(q.SEED.with_name("paradip_expected.json").read_text())
        signals = s.indicators(counts, eta, rows)
        self.assertEqual(len(signals), 93)
        records = q.replay_records(counts, eta)
        paired = []
        for r in records:
            test = s.trial(r, counts, signals)
            if test is None or "scheduled" not in r["trial"]:
                continue
            day = r["observed"]

            def visible(series, day=day):
                return {k: v for k, v in series.items() if k <= day}

            self.assertEqual(
                test,
                s.trial(
                    r,
                    visible(counts),
                    s.indicators(visible(counts), visible(eta), visible(rows)),
                ),
            )
            paired.append(dict(r, serviceTrial=dict(alarm=test[0])))
        self.assertEqual(len(paired), 216)
        scores = s.compare(paired)
        self.assertEqual(
            [scores[k]["cost"] for k in ("combined", "scheduled", "silent")],
            [77, 95, 66],
        )
        self.assertEqual(
            [
                scores["combined"][k]
                for k in ("confirmed", "false", "missed", "severeMissed")
            ],
            [8, 39, 12, 1],
        )
        r = dict(paired[-1])
        r.pop("serviceTrial")
        r.pop("actual")
        d = r["observed"]
        book = {(r["issued"], r["h"]): r}
        before = dict(
            day=d, at="2026-12-20T00:00:00Z", url="https://example.org/test.pdf"
        )
        s.freeze(book, counts, eta, rows, r["issued"], before)
        frozen = r["serviceTrial"].copy()
        self.assertNotIn("actual", r)
        rows[d] = dict(rows[d], digest="revision")
        s.freeze(book, counts, eta, rows, r["issued"], before)
        self.assertTrue(r["serviceExcluded"])
        self.assertEqual(frozen, r["serviceTrial"])
        r["actual"] = 10
        self.assertNotIn("scores", s.summary([r], r["target"])[0]["service"])

    def test_origin_and_jump_require_consecutive_days(self):
        import port_queue as q, port_service as s, port_alerts as a

        day = "2026-12-29"
        counts = {q.shift(day, -i): i % 6 for i in range(1, 48)}
        counts[day] = 13
        record = dict(h=3, target=day, cuts=[1, 3, 6, 9], actual=13)
        s.score_events([record], counts, q.thresholds, q.prior, a.jump)
        self.assertTrue(record["events"]["entered"] and record["events"]["jumped"])
        del counts[q.shift(day, -1)]
        s.score_events([record], counts, q.thresholds, q.prior, a.jump)
        self.assertEqual(s.summary([record], day)[0]["entered"]["n"], 0)

    def test_full_paradip_issue_retry_and_target_match(self):
        import copy
        import json
        import port_queue as q
        from unittest.mock import patch

        counts = json.loads(q.SEED.read_text())["port883"]
        expected = json.loads(q.SEED.with_name("paradip_expected.json").read_text())
        totals = json.loads(q.SEED.with_name("paradip_service.json").read_text())
        reports = {d: (n, url) for d, n, url in counts}

        def refresh(previous, observed, stamp):
            now = datetime.fromisoformat(stamp)
            waiting, url = reports[observed]
            ports = {
                "port883": dict(
                    bulletin=dict(
                        day=observed,
                        anchor=waiting + 1,
                        ready=waiting,
                        url=url,
                        at=stamp,
                        expected3=expected.get(observed),
                        kind="paradip",
                        service=totals[observed],
                    )
                )
            }
            # Carry only archive reports that would have been visible at collection.
            with patch.object(q, "SEED") as fixture:
                fixture.read_text.return_value = json.dumps(
                    {"port883": [x for x in counts if x[0] <= observed]}
                )
                fixture.with_name.return_value.read_text.return_value = json.dumps(
                    expected
                )
                q.collect(ports, previous, now)
            return ports

        late = refresh({}, "2026-12-21", "2026-12-25T10:00:00+00:00")
        self.assertFalse(late["port883"]["queue"]["records"])

        issued = refresh({}, "2026-12-21", "2026-12-22T02:00:00+00:00")
        records = issued["port883"]["queue"]["records"]
        self.assertEqual([r["h"] for r in records], [3, 5, 7])
        for r in records:
            self.assertIn("serviceTrial", r)
            self.assertEqual(r["sourceDigest"], totals["2026-12-21"]["digest"])
            self.assertEqual(r["issuedAt"], "2026-12-22T02:00:00+00:00")
            self.assertNotIn("actual", r)
        frozen = copy.deepcopy(records)
        retry = refresh(issued, "2026-12-22", "2026-12-22T09:00:00+00:00")
        self.assertEqual(retry["port883"]["queue"]["records"], frozen)
        target = refresh(retry, "2026-12-25", "2026-12-25T10:00:00+00:00")
        ledger = target["port883"]["queue"]
        first = ledger["records"][0]
        self.assertEqual(first["actual"], reports["2026-12-25"][0])
        self.assertNotIn("actual", ledger["records"][1])
        paired = ledger["verification"][0]["service"]
        self.assertEqual(paired["paired"], 1)
        self.assertEqual(len(paired["scores"]), 5)
        self.assertEqual(ledger["verification"][1]["service"]["paired"], 0)
        self.assertIn("entered", first["events"])
        self.assertEqual(paired["scores"]["combined"]["entered"]["n"], 1)
        retry_target = refresh(target, "2026-12-25", "2026-12-25T11:00:00+00:00")
        self.assertEqual(
            retry_target["port883"]["queue"]["verification"], ledger["verification"]
        )
        self.assertFalse(ledger["outlook"])
        self.assertEqual(first["serviceTrial"], frozen[0]["serviceTrial"])
        self.assertEqual(issued["port883"]["queue"]["records"], frozen)


class RegionalSourceTest(unittest.TestCase):
    now = datetime(2026, 12, 29, 22, tzinfo=timezone.utc)

    def test_bulk_zero_requires_complete_daily_window(self):
        from datetime import timedelta
        import port_evidence as evidence

        end = self.now.date()
        rows = {end - timedelta(days=i): [int(i >= 7), 1, 2] for i in range(63)}
        result = evidence.stats(rows)["dailyBulk"]
        self.assertEqual(result["week"], 0)
        self.assertEqual(result["previous"], [7] * 8)
        self.assertEqual(result["days"], 21)
        self.assertEqual(result["last"], "2026-12-22")
        del rows[end - timedelta(days=1)]
        with self.assertRaises(KeyError):
            evidence.stats(rows)

    def test_ice_order_zone_and_refresh(self):
        import port_local_sources as local

        def notice(number, day, zone):
            return (
                f'<p><a href="https://ampvanino.ru/wp-content/uploads/2026/12/{number}-kmp.pdf">'
                f"капитана морского порта Ванино № {number}/КМП от {day} "
                f"о введении ограничений ледового плавания на участке № {zone}</a></p>"
            )

        latest = notice(35, "29.12.2026", 1)
        older = notice(32, "09.12.2026", 3)
        page = (
            latest + older + notice(31, "08.12.2026", 1) + notice(36, "31.12.2026", 2)
        )
        data = local.vanino(page, self.now)
        self.assertEqual([r["number"] for r in data["items"]], [35, 32])
        with self.assertRaises(ValueError):
            local.vanino(latest.replace("ampvanino.ru", "example.com"), self.now)
        sites = {"port187": {}}
        with patch.object(local, "fetch", return_value=latest):
            local.collect(sites, {"port187": {"iceNotices": data}}, self.now)
        self.assertEqual(sites["port187"], {"iceNotices": dict(data, fallback=True)})

    def test_za_terminal_metric_dates(self):
        import port_local_sources as local

        url = (
            local.EWC
            + "wp-content/uploads/2026/12/BUSA-Cargo-Movement-Update-2026-12-13.pdf"
        )
        raw = (
            "www.saaff.org.za www.busa.org.za Cargo Movement Update Date: 13 December 2026 Weekly "
            "Richards Bay At RBCT, t he daily average coal throughput for the week increased to "
            "216,000 tons of coal per day. Average Time at Anchorage (days) Average Time at Berth (days) "
            "Durban DCT 11.5 4.4 Durban MPT 10.3 2.7 Port Elizabeth PECT 1.4 1.4 "
            "Source: Calculated from Marine Traffic AIS data, 2026 . Updated 15/12/2026"
        )
        result = local.saaff(raw, url, self.now)
        self.assertEqual(result["port1099"]["coal"], 216000)
        self.assertEqual(result["port311"]["day"], "2026-12-15")
        self.assertEqual(result["port311"]["week"], "2026-12-13")
        self.assertEqual(result["port311"]["anchorage"], 10.3)
        self.assertEqual(result["port948"]["terminal"], "PECT")
        self.assertEqual(
            set(local.saaff(raw.replace("15/12", "31/12"), url, self.now)), {"port1099"}
        )
        with self.assertRaises(ValueError):
            local.saaff(raw.replace("13 December", "6 December"), url, self.now)
        with self.assertRaises(ValueError):
            local.saaff(raw, url.replace("ewc.org.za", "example.org"), self.now)


class PortFollowupTest(unittest.TestCase):
    def test_repeat_requires_same_vessel_port_and_fresh_sequence(self):
        import tempfile
        import port_baltic as b
        from pathlib import Path
        from datetime import timedelta

        start = datetime(2026, 12, 28, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cache.json"

            def run(hour, ships=("1234567", "7654321"), pid="port1"):
                seen = start + timedelta(hours=hour)
                sites = {pid: {}}
                b.repeated_anchors(
                    path, {pid: [(imo, seen.timestamp()) for imo in ships]}, sites, seen
                )
                self.assertNotIn("1234567", path.read_text())
                self.assertNotIn("port1", path.read_text())
                return sites[pid].get("repeat")

            self.assertEqual(run(0)["matched"], 0)
            self.assertEqual(run(24)["over24"], 2)
            self.assertIsNone(run(24))
            self.assertEqual(
                run(48, ("1234567", "9000000")),
                dict(matched=1, over24=1, over48=1, longest=48),
            )
            self.assertEqual(run(72, pid="port2")["matched"], 0)
            self.assertEqual(run(104, pid="port2")["matched"], 0)
            run(120, ())
            self.assertEqual(run(144)["matched"], 0)
            path.write_text("bad")
            self.assertEqual(run(168)["matched"], 0)

    def test_radar_only_links_anchored_bulk(self):
        import tempfile
        import port_baltic as b
        from pathlib import Path
        from datetime import timedelta

        start = datetime(2026, 12, 28, tzinfo=timezone.utc)
        with tempfile.TemporaryDirectory() as folder:

            def run(hour, nav):
                now = start + timedelta(hours=hour)
                t = now.timestamp() * 1000
                ships = [
                    dict(
                        mmsi=i,
                        imo=1000000 + i,
                        shipType=70,
                        timestamp=t,
                        destination="RU LED",
                    )
                    for i in (1, 2)
                ]
                loc = dict(
                    dataUpdatedTime=now.isoformat(),
                    features=[
                        dict(
                            mmsi=i,
                            geometry=dict(coordinates=[30.2, 59.9]),
                            properties=dict(timestampExternal=t, navStat=nav, sog=0.3),
                        )
                        for i in (1, 2)
                    ],
                )
                summary = b.radar(
                    {},
                    loc,
                    ships,
                    now,
                    {"port1150": dict(point=[30.1, 59.9])},
                    {"1000001": [65000]},
                    {},
                    Path(folder) / "cache.json",
                )
                self.assertNotIn("1000001", str(summary))
                return summary["port1150"]

            self.assertEqual(run(0, 1)["anchor"], 1)
            self.assertEqual(run(24, 1)["repeat"]["matched"], 1)
            self.assertNotIn("repeat", run(25, 0))
            self.assertEqual(run(26, 1)["repeat"]["matched"], 0)

    def test_horizon_audit_does_not_pool_grade_counts_or_corrected_targets(self):
        import port_queue as q

        today = "2026-12-30"
        rows = [
            dict(h=3, target="2027-01-01"),
            dict(h=3, target="2026-12-29"),
            dict(h=3, target="2026-12-30", excluded=True),
            dict(
                h=5,
                target="2026-12-30",
                actual=0,
                estimate=2,
                base=0,
                cuts=[1, 2, 3, 4],
            ),
        ]
        windows = q.audit_windows(rows, q.metrics(rows, today), today)
        self.assertEqual(
            windows[0],
            dict(
                h=3,
                nextTarget="2027-01-01",
                awaiting=1,
                late=1,
                excluded=1,
                graded=0,
                blockers=["sample"],
            ),
        )
        self.assertEqual(windows[1]["graded"], 1)
        self.assertEqual(windows[1]["awaiting"], 0)
        self.assertIn("error", windows[1]["blockers"])
        self.assertIn("events", windows[1]["blockers"])
