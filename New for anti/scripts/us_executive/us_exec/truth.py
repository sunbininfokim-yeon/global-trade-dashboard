"""Donald Trump's own Truth Social posts, from the public archive's feed (trumpstruth.org); links go to Truth Social itself.

Free and without a key. The politics board (election_watch) reads the same feed and applies the same checks.
"""
from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import List

from . import web

FEED = "https://www.trumpstruth.org/feed"
HANDLE = "realDonaldTrump"
_TS, _EXT, _DC = "{https://truthsocial.com/ns}", "{https://www.trumpstruth.org/rss-extensions}", "{http://purl.org/dc/elements/1.1/}"


def _text(markup: str) -> str:
    markup = re.sub(r"(?i)<br\s*/?>|</p>", "\n", html.unescape(markup or ""))
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in html.unescape(re.sub(r"<[^>]+>", "", markup)).split("\n")]
    lines = [line for line in lines if not re.fullmatch(r"(?:View (?:image|video|link|media)s?\s*)+", line, re.I)]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def parse(body: bytes) -> List[dict]:
    rows = []
    for item in ET.fromstring(body).iter("item"):
        number, original = item.findtext(f"{_TS}originalId", ""), item.findtext(f"{_TS}originalUrl", "")
        if (item.findtext(f"{_DC}creator") != "Donald J. Trump" or item.findtext(f"{_EXT}postType") != "original"
                or item.findtext(f"{_EXT}removed") != "false" or not re.fullmatch(r"\d+", number)
                or not re.fullmatch(rf"https://truthsocial\.com/@{HANDLE}/(?:posts/)?{number}", original, re.I)):
            continue
        said = _text(item.findtext("description") or "") or _text(item.findtext("title") or "")
        if not re.search(r"[A-Za-z]{2}", re.sub(r"https?://\S+", "", said)) or re.match(r"\[No Title\]|(?:Video|Image|Photo|Media|Link)s? post from ", said):
            continue  # a picture or a bare link
        try:
            at = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone(timezone.utc).replace(microsecond=0)
        except (TypeError, ValueError):
            continue
        rows.append({"id": f"t{number}", "platform": "truth", "handle": HANDLE, "author": "Donald J. Trump", "text": said,
                     "at": at.isoformat(), "url": f"https://truthsocial.com/@{HANDLE}/posts/{number}"})
    return rows


def collect() -> List[dict]:
    return parse(web.get(FEED, timeout=40))
