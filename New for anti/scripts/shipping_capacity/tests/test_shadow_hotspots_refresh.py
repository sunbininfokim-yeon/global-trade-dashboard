"""Hotspot auto-refresh: LLM answers are kept only when the cited page backs them (no network)."""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from shipping_capacity import shadow_hotspots_refresh as r

PAGE = "<html><body><p>UANI tracked 57 ship-to-ship transfers of Iranian oil in the EOPL in November 2026, up from 26 in July.</p></body></html>"
CURATED = {"origins": {"IRN": "이란"}, "hotspots": [
    {"id": "east_malaysia", "name_ko": "EOPL", "coordinates": [104.6, 1.5], "origins": ["IRN"], "cargo_ko": "원유", "flow_ko": "이란 → 중국",
     "headline_ko": "42회", "period": "2026", "sources": [{"date": "2026-07"}]}]}


def answer(headline="이란 원유 STS 57회 (2026-11)", quote="UANI tracked 57 ship-to-ship transfers of Iranian oil in the EOPL in November 2026"):
    return "```json\n" + json.dumps({"found": True, "headline_ko": headline, "period": "2026-11", "detail_ko": "...",
                                     "sources": [{"org": "UANI", "title": "t", "date": "2026-12-01", "url": "https://example.org/a", "quote": quote}]}) + "\n```"


class RefreshTest(unittest.TestCase):
    def test_extract_json_from_fenced_reply(self):
        self.assertEqual(r.extract_json('blah {"found": false} tail'), {"found": False})
        self.assertIsNone(r.extract_json("no json"))

    def test_prompt_mentions_since_date(self):
        self.assertIn("AFTER 2026-07", r.prompt_for(CURATED["hotspots"][0], CURATED["origins"]))

    def test_verified_answer_is_kept(self):
        out = r.run(CURATED, lambda p: answer(), {}, fetch=lambda u: PAGE)
        self.assertEqual(out["updates"]["east_malaysia"]["sources"][0]["url"], "https://example.org/a")
        self.assertEqual(out["rejected"], [])

    def test_redirect_link_is_replaced_by_final_url(self):
        out = r.run(CURATED, lambda p: answer(), {}, fetch=lambda u: ("https://news.example.com/story", PAGE))
        self.assertEqual(out["updates"]["east_malaysia"]["sources"][0]["url"], "https://news.example.com/story")

    def test_quote_not_on_page_is_rejected(self):
        out = r.run(CURATED, lambda p: answer(quote="UANI tracked 99 ship-to-ship transfers of Iranian oil in the EOPL"), {}, fetch=lambda u: PAGE)
        self.assertNotIn("east_malaysia", out["updates"])
        self.assertIn("quote not on page", out["rejected"][0]["reason"])

    def test_headline_number_must_be_in_quote(self):
        out = r.run(CURATED, lambda p: answer(headline="이란 원유 STS 80회"), {}, fetch=lambda u: PAGE)
        self.assertIn("not in verified quotes", out["rejected"][0]["reason"])

    def test_previous_updates_survive_and_not_found_is_quiet(self):
        prev = {"updates": {"east_malaysia": {"headline_ko": "old"}}}
        out = r.run(CURATED, lambda p: '{"found": false}', prev, fetch=lambda u: PAGE)
        self.assertEqual(out["updates"]["east_malaysia"]["headline_ko"], "old")
        self.assertEqual((out["rejected"], out["errors"]), ([], []))

    def test_no_key_skips(self):
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "", "AI_STUDIO_API_KEY": ""}):
            self.assertEqual(r.main(["--output", "/nonexistent/x.json"]), 0)

    def test_grok_preferred_over_gemini(self):
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "k", "AI_STUDIO_API_KEY": "g"}):
            self.assertEqual(r.provider()[0], "grok")
        with mock.patch.dict(os.environ, {"XAI_API_KEY": "", "AI_STUDIO_API_KEY": "g"}):
            self.assertEqual(r.provider()[0], "gemini")


if __name__ == "__main__":
    unittest.main()
