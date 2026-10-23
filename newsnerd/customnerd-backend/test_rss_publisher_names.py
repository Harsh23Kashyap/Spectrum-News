import unittest

import user_search_apis as u

FEED = """<rss><channel>
<item><title>Israel preparing full lockdown of occupied West Bank - Al Jazeera</title>
<link>https://news.google.com/rss/articles/abc?oc=5</link>
<pubDate>Fri, 23 Oct 2026 01:00:00 GMT</pubDate>
<source url="https://www.aljazeera.com">Al Jazeera</source></item>
</channel></rss>"""


class RssPublisherNames(unittest.TestCase):
    def test_generic_google_news_feed_uses_item_publisher(self):
        items = u._extract_rss_items(FEED, "Google News (en)", "en", "unknown")
        self.assertEqual(items[0]["source"], "Al Jazeera")

    def test_curated_profile_keeps_its_own_name(self):
        # A curated "Reuters" profile backed by a Google News site: search.
        items = u._extract_rss_items(FEED, "Reuters", "en", "very_high")
        self.assertEqual(items[0]["source"], "Reuters")

    def test_missing_source_element_falls_back_to_feed_name(self):
        feed = FEED.replace('<source url="https://www.aljazeera.com">Al Jazeera</source>', "")
        items = u._extract_rss_items(feed, "Google News (en)", "en", "unknown")
        self.assertEqual(items[0]["source"], "Google News (en)")


if __name__ == "__main__":
    unittest.main()
