"""Public decree parsing and military leadership handover regressions."""

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import unittest

from politics_office_terms import is_in_term
from refresh_ukr_politics_news import directory, seed_terms, update_appointments
from ukr_politics_appointments import MOD, PRESIDENT, decree_candidates, decree_events, mod_events

CONFIG = json.loads((Path(__file__).resolve().parents[1] / "config/ukr_politics_sources.json").read_text())
TITLES = CONFIG["appointment_titles"]
OFFICE = "general-staff-chief"
DAY = "2026-12-17"


def decree(body, number=1200, day=16):
    page = f"""<article><h1><span>УКАЗ ПРЕЗИДЕНТА УКРАЇНИ</span> №{number}/2026</h1>
      <p>{body}</p><p>{day} грудня 2026 року</p></article>"""
    return decree_events(page.encode(), f"{PRESIDENT}/documents/{number}2026-62000", TITLES)


def preview(office, name):
    return f'<main><h1>Official release</h1><article><p>{office}</p><p>{name}</p></article></main>'


class UkraineAppointmentsTest(unittest.TestCase):
    def setUp(self):
        self.terms = seed_terms(CONFIG)
        self.rosters = {
            key: {"status": "ok", "offices": [row for row in self.terms if row["source"] == key and not row["until"]],
                  "checked_at": DAY, "last_verified": DAY, "complete": True} for key in TITLES
        }
        self.previous = {"office_rosters": {
            key: {**row, "last_verified": "2026-12-13"} for key, row in deepcopy(self.rosters).items()
        }}

    def active(self, terms):
        return [row for row in terms if row["source"] == OFFICE and is_in_term(row, DAY)]

    def test_decree_calendar_follows_effective_date_and_targets_correct_office(self):
        future = decree("Призначити АНДРІЙЧУКА Олега Івановича начальником Генерального штабу Збройних Сил України з 19 грудня 2026 року.")
        self.assertEqual(future[0]["effective_on"], "2026-12-19")
        terms, _ = update_appointments(CONFIG, self.previous, self.rosters, self.terms, future, DAY)
        self.assertEqual(self.active(terms)[0]["person_id"], "skibiuk")
        self.assertEqual(decree("Призначити АНДРІЙЧУКА Олега Івановича заступником начальника Генерального штабу Збройних Сил України."), [])
        self.assertEqual(decree("Присвоїти військове звання. Призначити."), [])

    def test_dismissal_vacancy_retried_then_acting_successor(self):
        dismissal = decree("Звільнити СКИБЮКА Ігоря Анатолійовича з посади начальника Генерального штабу Збройних Сил України.")
        terms, events = update_appointments(CONFIG, self.previous, self.rosters, self.terms, dismissal, DAY)
        self.assertEqual(self.active(terms), [])
        self.assertEqual(self.rosters[OFFICE]["status"], "ended")
        self.assertEqual(self.rosters[OFFICE]["appointment"]["effective_on"], "2026-12-16")
        self.assertNotIn("skibiuk", directory(CONFIG, terms, DAY))
        acting = decree("Покласти на АНДРІЙЧУКА Олега Івановича тимчасове виконання обов’язків начальника Генерального штабу Збройних Сил України.",
                        number=1201, day=17)
        after_vacancy = {"office_rosters": deepcopy(self.rosters), "office_appointments": events}
        terms, events = update_appointments(CONFIG, after_vacancy, self.rosters, terms, acting, DAY)
        self.assertEqual(self.active(terms)[0]["name"], "Олега Івановича Андрійчука")
        self.assertTrue(self.active(terms)[0]["acting"])
        self.assertEqual(self.active(terms)[0]["since"], DAY)
        after_successor = {"office_rosters": deepcopy(self.rosters), "office_appointments": events}
        repeated, _ = update_appointments(CONFIG, after_successor, self.rosters, terms, acting, DAY)
        self.assertEqual(repeated, terms)

    def test_outdated_roster_and_conflicting_press_do_not_override_decree(self):
        appointment = decree("Призначити АНДРІЙЧУКА Олега Івановича начальником Генерального штабу Збройних Сил України.")
        same_day = {**appointment[0], "name": "Ihor Skibiuk", "source": "mod", "number": 0,
                    "url": f"{MOD}/en/news/test"}
        terms, _ = update_appointments(CONFIG, self.previous, self.rosters, self.terms, [same_day, *appointment], DAY)
        self.assertEqual(self.active(terms)[0]["name"], "Олега Івановича Андрійчука")
        self.assertTrue(self.rosters[OFFICE]["appointment_conflict"])
        self.assertEqual(self.active(terms)[0]["since"], "2026-12-16")

    def test_older_appointment_and_wrong_person_dismissal_do_not_remove_holder(self):
        old_press = {"office": OFFICE, "name": "Andrii Hnatov", "action": "appoint", "source": "mod",
                     "number": 0, "effective_on": "2025-03-16", "published_on": "2025-03-16", "url": f"{MOD}/en/news/older"}
        wrong = decree("Звільнити ГНАТОВА Андрія Івановича з посади начальника Генерального штабу Збройних Сил України.")
        terms, _ = update_appointments(CONFIG, self.previous, self.rosters, self.terms, [old_press, *wrong], DAY)
        self.assertEqual(self.active(terms)[0]["person_id"], "skibiuk")

    def test_mod_fallback_identifies_both_heads_and_ignores_a_nominee_or_deputy(self):
        participants = ("The acting minister has presented the new Commander-in-Chief of the Armed Forces of Ukraine, "
                        "Major General Mykhailo Drapatyi, and the new Chief of the General Staff of the Armed Forces of Ukraine, Major General Ihor Skibiuk.")
        body = preview(participants, "The President proposed to appoint Ivan Tsymbal as Deputy Minister of Defence of Ukraine.")
        raw = ('<meta property="article:published_time" content="2026-12-16T22:45:00Z">' + body).encode()
        url = f"{MOD}/en/news/example"
        result = mod_events(raw, url, TITLES)
        self.assertEqual({(row["office"], row["name"]) for row in result}, {("commander", "Mykhailo Drapatyi"), (OFFICE, "Ihor Skibiuk")})
        self.assertTrue(all(row["published_on"] == "2026-12-17" for row in result))

    def test_register_discovers_only_targeted_document_links(self):
        source = """<ul><li><a href="/documents/12002026-62000">УКАЗ №1200/2026</a>
            <p>Про призначення О. Андрійчука начальником Генерального штабу Збройних Сил України</p></li>
            <li><a href="/documents/12012026-62001">Про присвоєння військового звання</a></li>
            <li><a href="https://unrelated.example/documents/12022026-62002">Про призначення О. Андрійчука начальником Генерального штабу Збройних Сил України</a></li></ul>"""
        self.assertEqual(decree_candidates(lambda url: source.encode(), TITLES, date(2026, 12, 17), date(2026, 12, 13)),
                         [f"{PRESIDENT}/documents/12002026-62000"])
