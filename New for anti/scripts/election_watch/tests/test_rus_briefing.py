import re
import unittest

from politics_office_terms import person_terms, reconcile_terms
from refresh_rus_politics_news import (
    accepted, apply_events, extract_appointments, name_patterns,
    normalize_news, people_index, seat,
)


class RussiaPoliticsTests(unittest.TestCase):
    def setUp(self):
        a = seat("defence-minister", "국방장관", "mod", "military", "Сергей Шойгу", "쇼이구", "Sergei Shoigu", "https://kremlin.ru")
        b = seat("chief-general-staff", "총참모장", "general_staff", "military", "Андрей Белоусов", "벨로우소프", "Andrei Belousov", "https://kremlin.ru")
        self.initial = reconcile_terms([], {"public":{"status":"reference", "offices":[a,b]}}, "2026-11-01")
        self.people = people_index(self.initial)
        self.url = "https://publication.pravo.gov.ru/document/0001202612050001"

    def test_signed_order_and_former_office_are_separate(self):
        text = "Назначить Белоусова Андрея Министром обороны Российской Федерации."
        events = extract_appointments("О Министре обороны Российской Федерации", self.url, "2026-12-05", text, self.people)
        self.assertEqual(len(events), 1)
        self.assertIsNotNone(events[0]["person_id"])
        history = apply_events(self.initial, events, self.people, "2026-12-06")
        people = people_index(history)
        pats = {pid:re.compile("|".join(name_patterns(person))) for pid,person in people.items()}
        matched, scopes = normalize_news("Бывший министр обороны России Сергей Шойгу выступил", "2026-12-06",
            {},pats,person_terms(history),{"defence-minister":"министр обороны россии"})
        self.assertEqual(len(matched),1)
        self.assertNotIn("mod",scopes)
        self.assertTrue(any(x["office_id"]=="defence-minister" and x["until"]=="2026-12-05" for x in history))

    def test_unknown_holders_are_reviewed_and_media_cannot_change_roles(self):
        text = "Назначить Иванова Петра Министром обороны Российской Федерации."
        self.assertEqual(extract_appointments("О Министре обороны", "https://news.example/document", "2026-12-05", text, self.people), [])
        events = extract_appointments("О Министре обороны", self.url, "2026-12-05", text, self.people)
        self.assertIsNone(events[0]["person_id"])
        self.assertEqual(apply_events(self.initial, events, self.people, "2026-12-06"), self.initial)

    def test_military_briefing_filters_combat_bulletins(self):
        self.assertFalse(accepted("Минобороны сообщило об ударах"))
        self.assertTrue(accepted("Открытое обсуждение бюджета Министерства обороны"))


if __name__ == "__main__":
    unittest.main()
