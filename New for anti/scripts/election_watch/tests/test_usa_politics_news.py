from datetime import datetime, timezone
from gzip import compress
from html import escape
from io import BytesIO
import json
import unittest
from unittest.mock import patch

from refresh_usa_politics_news import CONFIG, feed_url, fetch, refresh, spread, with_foreign_policy_archive
from usa_politics_topics import classify


NOW = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)
REGISTRY = json.loads(CONFIG.read_text(encoding="utf-8"))


def source(source_id):
    return next(row for row in REGISTRY["sources"] if row["id"] == source_id)


def item(title, link, description="", extra=""):
    return (f"<item><title>{escape(title)}</title><link>{escape(link)}</link>"
            "<pubDate>Sat, 05 Dec 2026 12:00:00 GMT</pubDate>"
            f"<description>{escape(description)}</description>{extra}</item>")


def rss(*items):
    return ("<rss><channel>" + "".join(items) + "</channel></rss>").encode()


class PoliticsNewsTest(unittest.TestCase):
    def test_fetch_decodes_a_compressed_feed(self):
        expected = rss(item("A press release", "https://example.org/news"))
        response = BytesIO(compress(expected))
        response.headers = {"Content-Encoding": "gzip"}
        with patch("refresh_usa_politics_news.urlopen", return_value=response):
            self.assertEqual(fetch("https://example.org/feed"), expected)

    def refresh_fixture(self, feeds, previous=None):
        config = {**REGISTRY, "sources": [source(source_id) for source_id in feeds]}
        by_url = {feed_url(source(key)): value for key, value in feeds.items()}
        return refresh(config, previous or {}, NOW, by_url.__getitem__)

    def test_primary_secondary_and_abstention(self):
        topics = classify("Witkoff hosts Senate briefing on Ukraine peace talks")
        self.assertEqual([row["topic"] for row in topics], ["security", "domestic"])
        self.assertIn("peace talks", topics[0]["evidence"])
        self.assertEqual(classify("Fed cuts interest rates")[0]["topic"], "finance")
        self.assertEqual(classify("Trump announces new tariffs under Section 232")[0]["topic"], "trade")
        self.assertEqual(classify("Presidential Message on Hanukkah")[0]["topic"], "religion")
        self.assertEqual(classify("A statement about the park")[0]["topic"], "unclassified")

    def test_truth_archive_uses_original_account_links_and_removes_deleted_posts(self):
        source_id = "trump-truth-archive"

        def post(post_id, *, post_type="original", removed="false", username="realDonaldTrump"):
            return item(
                "New tariffs under Section 232", f"https://www.trumpstruth.org/statuses/{post_id}",
                extra=(
                    '<dc:creator xmlns:dc="http://purl.org/dc/elements/1.1/">Donald J. Trump</dc:creator>'
                    f'<ts:originalId xmlns:ts="https://truthsocial.com/ns">{post_id}</ts:originalId>'
                    '<ts:originalUrl xmlns:ts="https://truthsocial.com/ns">'
                    f'https://truthsocial.com/@{username}/{post_id}</ts:originalUrl>'
                    '<a:postType xmlns:a="https://www.trumpstruth.org/rss-extensions">'
                    f'{post_type}</a:postType>'
                    f'<a:removed xmlns:a="https://www.trumpstruth.org/rss-extensions">{removed}</a:removed>'
                ),
            )

        payload = self.refresh_fixture({source_id: rss(
            post(101), post(102, post_type="repost"), post(103, username="OtherAccount"),
        )})
        [row] = payload["items"]
        self.assertEqual(row["url"], "https://truthsocial.com/@realDonaldTrump/posts/101")
        self.assertEqual(row["stream"], "social")
        self.assertEqual(row["people"], [{"id": "trump", "match": "author"}])
        self.assertEqual(row["topics"][0]["topic"], "trade")

        updated = self.refresh_fixture({source_id: rss(post(101, removed="true"))}, payload)
        self.assertEqual(updated["items"], [])
        self.assertEqual(updated["sources"][0]["status"], "ok")

    def test_white_house_kind_and_person_identity(self):
        payload = self.refresh_fixture({"white-house-actions": rss(
            item("President Trump raises tariffs", "https://www.whitehouse.gov/presidential-actions/one/?utm_source=rss",
                 extra="<category>Executive Orders</category>"),
            item("Melania Trump visits Blair House", "https://www.whitehouse.gov/presidential-actions/two/"),
        )})
        rows = {row["kind"]: row for row in payload["items"]}
        order = rows["executive_order"]
        self.assertEqual(order["url"], "https://www.whitehouse.gov/presidential-actions/one/")
        self.assertEqual(order["people"], [{"id": "trump", "match": "mention"}])
        self.assertEqual(rows["presidential_action"]["people"], [])

    def test_press_matches_only_accepted_publishers_and_merges_queries(self):
        title = "Analysis: Steve Witkoff and the Ukraine peace talks - AP News"
        source_tag = '<source url="https://apnews.com">AP News</source>'
        payload = self.refresh_fixture({
            "witkoff-news": rss(item(title, "https://apnews.com/article/one?oc=5", extra=source_tag)),
            "witkoff-analysis": rss(
                item(title, "https://apnews.com/article/two", extra=source_tag),
                item(title, "https://apnews.com/article/three",
                     extra='<source url="https://apnews.com.example.com">AP News</source>'),
                item("Opinion | Prospects for the Ukraine war - AP News",
                     "https://apnews.com/article/four", extra=source_tag),
            ),
        })
        rows = {row["kind"]: row for row in payload["items"]}
        self.assertEqual(len(payload["items"]), 2)
        self.assertEqual(rows["analysis"]["source_ids"], ["witkoff-news", "witkoff-analysis"])
        self.assertEqual(rows["analysis"]["publisher"], "AP")
        self.assertEqual(rows["opinion"]["people"], [{"id": "witkoff", "match": "search"}])

    def test_one_publisher_cannot_fill_a_search(self):
        rows = [{"publisher": "A", "n": n} for n in range(9)] + [{"publisher": "B", "n": 9}]
        self.assertEqual([row["n"] for row in spread(rows, 30)], [0, 1, 2, 3, 4, 9])
        self.assertEqual(len(spread(rows, 3)), 3)

    def test_google_news_rows_are_not_carried_over(self):
        source_tag = '<source url="https://apnews.com">AP</source>'
        first = self.refresh_fixture({"witkoff-news": rss(item("Steve Witkoff visits Kyiv for peace talks", "https://apnews.com/article/one", extra=source_tag))})
        self.assertEqual(len(self.refresh_fixture({"witkoff-news": rss()}, first)["items"]), 1)
        first["items"][0]["url"] = "https://news.google.com/rss/articles/one"
        self.assertEqual(self.refresh_fixture({"witkoff-news": rss()}, first)["items"], [])

    def test_foreign_policy_archive_drops_google_news_links(self):
        def row(key, url):
            return {"id": key, "url": url, "stream": "news", "source_ids": ["state"], "published_at": "2026-11-01T00:00:00+00:00",
                    "foreign_policy": {"countries": [], "regions": []}}
        previous = {"foreign_policy_archive": [row("g", "https://news.google.com/rss/articles/one"), row("d", "https://apnews.com/one")]}
        with patch("refresh_usa_politics_news.current_geography", side_effect=lambda value: value):
            payload = with_foreign_policy_archive({"items": []}, previous, NOW)
        self.assertEqual([item["id"] for item in payload["foreign_policy_archive"]], ["d"])

    def test_majority_leader_preserves_document_id_when_upgrading_http(self):
        payload = self.refresh_fixture({"house-majority": rss(
            item("The Republican Recap", "http://www.majorityleader.gov/news/documentsingle.aspx?DocumentID=6137"),
            item("Unrelated link", "http://www.example.org/news/documentsingle.aspx?DocumentID=6137"),
        )})
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["url"],
                         "https://www.majorityleader.gov/news/documentsingle.aspx?DocumentID=6137")

    def test_historical_record_does_not_appear_as_recent(self):
        payload = self.refresh_fixture({"congress": rss(
            item("Congressional Record in 2019", "https://www.govinfo.gov/app/details/CREC-2019-05-23"),
            item("Congressional Record in 2026", "https://www.govinfo.gov/app/details/CREC-2026-12-04"),
        )})
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["document_date"], "2026-12-04")

    def test_religion_can_overlap_domestic_and_regular_faith_is_not_a_signal(self):
        tags = classify("Senate hearing on religious freedom in schools")
        self.assertEqual([row["topic"] for row in tags], ["religion", "domestic"])
        self.assertNotIn("religion", {row["topic"] for row in classify("Voters lose faith in the economy")})

    def test_chamber_search_uses_title_evidence_without_a_person_requirement(self):
        ap = '<source url="https://apnews.com">AP</source>'
        payload = self.refresh_fixture({"senate-news": rss(
            item("U.S. Senate panel votes on funding - AP", "https://apnews.com/article/one", extra=ap),
            item("State Senate approves budget - AP", "https://apnews.com/article/two", extra=ap),
            item("House Republicans pass bill - AP", "https://apnews.com/article/three", extra=ap),
        )})
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["institutions"], ["senate", "congress"])
        self.assertEqual(payload["items"][0]["stream"], "news")

    def test_religion_publisher_links_directly_and_requires_us_relevance(self):
        rns = "https://religionnews.com/"
        payload = self.refresh_fixture({"religion-news": rss(
            item("Congress hears arguments on religious freedom", rns + "one/", extra="<category>Opinion</category>"),
            item("Parliament in Canada debates religious freedom", rns + "two/"),
            item("Neighbors restore old synagogue in New York", rns + "three/", extra="<category>U.S.</category>"),
        )})
        rows = {row["url"]: row for row in payload["items"]}
        self.assertEqual(set(rows), {rns + "one/", rns + "three/"})
        self.assertEqual(rows[rns + "one/"]["kind"], "opinion")
        self.assertEqual(rows[rns + "one/"]["publisher"], "Religion News Service")
        self.assertEqual(rows[rns + "one/"]["stream"], "news")
        self.assertIn("religion", {tag["topic"] for tag in rows[rns + "one/"]["topics"]})

    def test_retained_legacy_item_gets_filters_without_refetching(self):
        first = self.refresh_fixture({"white-house-briefings": rss(
            item("Presidential Message on Hanukkah", "https://www.whitehouse.gov/briefings-statements/one/")
        )})
        old = first["items"][0]
        del old["stream"], old["institutions"]
        old["topics"] = [{"topic": "unclassified", "evidence": []}]
        later = self.refresh_fixture({"white-house-briefings": b"<html />", "witkoff-news": rss()}, first)
        restored = later["items"][0]
        self.assertEqual(restored["stream"], "policy")
        self.assertEqual(restored["institutions"], ["white_house"])
        self.assertEqual(restored["topics"][0]["topic"], "religion")

    def test_treasury_index_matches_quotes_and_survives_an_article_outage(self):
        treasury = source("treasury-official")
        base = "https://home.treasury.gov"
        index_path = "/news-data/press-releases/search/2026.json"
        quoted_url = base + "/news/press-releases/sb0701/"
        readout_url = base + "/news/press-releases/sb0703/"
        manifest = {"category": "press-releases", "searchShards": [
            {"startYear": 2026, "path": index_path},
        ]}
        entries = {"category": "press-releases", "items": [
            {"title": "Treasury updates sanctions", "url": "/news/press-releases/sb0701/",
             "date": "2026-12-02", "datetime": "2026-12-02T11:00:00Z"},
            {"title": "Secretary Bessent’s call with the finance minister", "url": "/news/press-releases/sb0703/",
             "date": "2026-12-03", "datetime": "2026-12-03T14:50:00Z", "subcategory": {"slug": "readouts"}},
            {"title": "Invalid external entry", "url": "https://example.com/news/press-releases/sb0702/",
             "date": "2026-12-02", "datetime": "2026-12-02T11:00:00Z"},
        ]}
        responses = {
            treasury["manifest_url"]: json.dumps(manifest).encode(),
            base + index_path: json.dumps(entries).encode(),
            quoted_url: b'<div class="field--name-field-news-body"><p>Scott Bessent spoke about banking.</p></div>',
            readout_url: b'<div class="field--name-body">Twitter Facebook</div>',
        }

        def read(url):
            if url not in responses:
                raise OSError("article unavailable")
            return responses[url]

        config = {**REGISTRY, "sources": [treasury]}
        directory = {"bessent": {"names": ["Scott Bessent"], "mentions": ["Secretary Bessent"],
                                 "label": "스콧 베선트", "roles": []}}
        first = refresh(config, {}, NOW, read, directory=directory)
        self.assertEqual(len(first["items"]), 2)
        readout, quoted = first["items"]
        self.assertEqual(readout["kind"], "readout")
        self.assertEqual(readout["body_state"], "title_only")
        self.assertEqual(readout["people"], [{"id": "bessent", "match": "mention"}])
        self.assertEqual(quoted["document_date"], "2026-12-02")
        self.assertEqual(quoted["institutions"], ["treasury"])
        self.assertEqual(quoted["body_state"], "verified")
        self.assertEqual(quoted["people"], [{"id": "bessent", "match": "mention"}])
        del responses[quoted_url]
        later = refresh(config, first, NOW, read, directory=directory)
        self.assertEqual(later["items"], first["items"])
        self.assertEqual(later["sources"][0]["title_only_count"], 1)

    def test_state_official_video_ignores_boilerplate_and_unverified_channel(self):
        channel = source("state-official-videos")["channel_id"]
        atom = f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="urn:yt" xmlns:media="urn:media">
          <entry><title>Secretary Rubio meets with NATO Secretary General</title>
            <link href="https://www.youtube.com/watch?v=one"/><published>2026-12-02T15:00:00Z</published>
            <yt:channelId>{channel}</yt:channelId></entry>
          <entry><title>Happy Thanksgiving</title>
            <link href="https://www.youtube.com/watch?v=two"/><published>2026-12-02T14:00:00Z</published>
            <yt:channelId>{channel}</yt:channelId>
            <media:group><media:description>Happy Thanksgiving.
----------
Under the leadership of Secretary of State Marco Rubio.</media:description></media:group></entry>
          <entry><title>Secretary Rubio speaks</title>
            <link href="https://www.youtube.com/watch?v=three"/><published>2026-12-02T13:00:00Z</published>
            <yt:channelId>unrelated</yt:channelId></entry>
          <entry><title>Secretary Rubio speaks</title>
            <link href="https://www.youtube.com/shorts/Four"/><published>2026-12-02T12:00:00Z</published>
            <yt:channelId>{channel}</yt:channelId></entry>
        </feed>"""
        config = {**REGISTRY, "sources": [source("state-official-videos")]}
        directory = {"rubio": {"names": ["Marco Rubio"], "mentions": ["Secretary Rubio"],
                               "label": "마코 루비오", "roles": []}}
        payload = refresh(config, {}, NOW, lambda _url: atom.encode(), directory=directory)
        self.assertEqual(len(payload["items"]), 2)
        meeting, greeting = payload["items"]
        self.assertEqual(meeting["kind"], "official_video")
        self.assertEqual(meeting["stream"], "policy")
        self.assertEqual(meeting["people"], [{"id": "rubio", "match": "mention"}])
        self.assertEqual(greeting["people"], [])

    def test_failed_source_preserves_rows_and_total_failure_raises(self):
        first = self.refresh_fixture({"white-house-briefings": rss(
            item("President Trump announces appointment", "https://www.whitehouse.gov/briefings-statements/one/")
        )})
        later = self.refresh_fixture({"white-house-briefings": b"<html />", "witkoff-news": rss()}, first)
        self.assertEqual(later["sources"][0]["status"], "stale")
        self.assertEqual(later["items"], first["items"])
        with self.assertRaisesRegex(RuntimeError, "All U.S. politics feeds failed"):
            self.refresh_fixture({"white-house-briefings": b"<html />"}, first)


if __name__ == "__main__":
    unittest.main()
