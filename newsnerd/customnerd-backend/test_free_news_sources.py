import unittest
from unittest import mock

import free_news_sources as fns


def fake_extract(text, source, lang, factuality):
    return [{"title_original": t, "description_original": "", "url": "https://x.test/" + t.replace(" ", "-"),
             "publishedAt": "", "source": source, "source_language": lang, "source_factuality": factuality,
             "thumbnail_url": "", "image_url": "", "resolved_source_url": ""} for t in text.split("|") if t]


class FreeSources(unittest.TestCase):
    def setUp(self):
        fns._cache.clear()

    def test_topics_detected(self):
        self.assertIn("sports", fns.detect_topics(["Is the NHL planning to expand to Houston"]))
        self.assertIn("tech", fns.detect_topics(["OpenAI new chip announcement"]))
        self.assertIn("health", fns.detect_topics(["new flu vaccine rollout"]))
        self.assertEqual(fns.detect_topics(["zzz qqq"])[:2], ["world", "us"])

    def test_every_topic_has_feeds(self):
        for topic in fns.TOPIC_KEYWORDS:
            if topic != "us" or True:
                self.assertTrue(fns.TOPIC_FEEDS.get(topic), topic)
        self.assertGreaterEqual(sum(len(v) for v in fns.TOPIC_FEEDS.values()), 40)

    def test_anchor_filter_requires_named_entities(self):
        a = fns.anchor_terms(["Is the NHL planning to expand to Houston"])
        self.assertEqual(a, ["nhl", "houston"])
        keep = {"title_original": "NHL owners discuss Houston team", "description_original": ""}
        drop = {"title_original": "Democrats expand battleground for House", "description_original": ""}
        terms = fns.query_terms(["Is the NHL planning to expand to Houston"])
        self.assertTrue(fns._topic_matches(keep, terms, a))
        self.assertFalse(fns._topic_matches(drop, terms, a))

    def test_no_entities_needs_two_words(self):
        terms = fns.query_terms(["climate report summary"])
        one = {"title_original": "Climate news", "description_original": ""}
        two = {"title_original": "Climate report released", "description_original": ""}
        self.assertFalse(fns._topic_matches(one, terms, []))
        self.assertTrue(fns._topic_matches(two, terms, []))

    def test_collect_merges_and_filters(self):
        def fake_get(url, **kw):
            body = "NHL Houston expansion talk|Weather in Paris" if "bing.com" in url else "NHL playoff recap|Cooking tips"
            r = mock.Mock(); r.text = body; r.json.return_value = {"hits": [], "articles": []}; r.raise_for_status = lambda: None
            return r
        with mock.patch.object(fns, "_get", fake_get), mock.patch.object(fns, "gdelt", lambda q, d=7: []), \
                mock.patch.dict("os.environ", {"NEWSNERD_FREE_SOURCES": "1"}):
            items, stats = fns.collect_free_items(["Is the NHL planning to expand to Houston"], fake_extract)
        titles = {i["title_original"] for i in items}
        self.assertIn("NHL Houston expansion talk", titles)
        self.assertIn("NHL playoff recap", titles)
        self.assertNotIn("Weather in Paris", titles)
        self.assertNotIn("Cooking tips", titles)
        self.assertGreater(stats["counts"]["topic"], 0)

    def test_switch_off(self):
        with mock.patch.dict("os.environ", {"NEWSNERD_FREE_SOURCES": "0"}):
            self.assertEqual(fns.collect_free_items(["NHL Houston"], fake_extract), ([], {}))

    def test_network_failure_is_quiet(self):
        with mock.patch.object(fns, "_get", side_effect=RuntimeError("down")), mock.patch.object(fns, "gdelt", lambda q, d=7: []):
            items, _ = fns.collect_free_items(["NHL Houston"], fake_extract)
        self.assertEqual(items, [])

    def test_bing_items_credit_real_publisher_and_link(self):
        feed = (
            "<rss><channel><item><title>Israel orders West Bank lockdown</title>"
            "<link>http://www.bing.com/news/apiclick.aspx?ref=FexRss&amp;aid=&amp;url=https%3a%2f%2fwww.nbcnews.com%2fworld%2fstory-1&amp;mkt=en-us</link>"
            "<News:Source>NBC News</News:Source></item></channel></rss>"
        )

        def extract(text, source, lang, factuality):
            # Mirrors the real RSS extractor: Bing's redirect link and a feed-level source.
            return [{"title_original": "Israel orders West Bank lockdown", "source": source,
                     "url": "http://www.bing.com/news/apiclick.aspx?ref=FexRss&aid=&url=https%3a%2f%2fwww.nbcnews.com%2fworld%2fstory-1&mkt=en-us",
                     "resolved_source_url": ""}]

        with mock.patch.object(fns, "_get", return_value=mock.Mock(text=feed)):
            items = fns.bing_news("West Bank lockdown", extract)
        self.assertEqual(items[0]["source"], "NBC News")
        self.assertEqual(items[0]["url"], "https://www.nbcnews.com/world/story-1")


if __name__ == "__main__":
    unittest.main()
