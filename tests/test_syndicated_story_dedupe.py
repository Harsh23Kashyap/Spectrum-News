import sys
import types
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "newsnerd" / "customnerd-backend"
sys.path.insert(0, str(BACKEND_DIR))

if "newsapi" not in sys.modules:
    newsapi_stub = types.ModuleType("newsapi")
    newsapi_stub.NewsApiClient = object
    sys.modules["newsapi"] = newsapi_stub

import user_search_apis


class SyndicatedStoryDedupeTest(unittest.TestCase):
    def test_tracking_variants_of_same_url_dedupe(self):
        articles = [
            {
                "title": "Researchers publish a detailed climate resilience report",
                "url": "https://www.example.com/story/climate-report?utm_source=rss&ref=feed",
            },
            {
                "title": "Researchers publish a detailed climate resilience report",
                "url": "http://example.com/story/climate-report/",
            },
        ]
        self.assertEqual(1, len(user_search_apis._dedupe_articles(articles)))

    def test_substantial_syndicated_title_dedupes_across_publishers(self):
        articles = [
            {
                "source": "Associated Press",
                "title": "State regulators approve the regional water conservation plan after months of review",
                "url": "https://apnews.com/article/water-plan",
            },
            {
                "source": "Local Outlet",
                "title": "State regulators approve the regional water conservation plan after months of review",
                "url": "https://local.example/news/water-plan",
            },
        ]
        deduped = user_search_apis._dedupe_articles(articles)
        self.assertEqual(1, len(deduped))
        self.assertEqual("Associated Press", deduped[0]["source"])

    def test_short_shared_titles_do_not_dedupe(self):
        articles = [
            {"title": "Live updates", "url": "https://one.example/live-a"},
            {"title": "Live updates", "url": "https://two.example/live-b"},
        ]
        self.assertEqual(2, len(user_search_apis._dedupe_articles(articles)))

    def test_non_tracking_query_parameters_still_distinguish_articles(self):
        articles = [
            {"title": "Archive item", "url": "https://example.com/article?id=1"},
            {"title": "Archive item", "url": "https://example.com/article?id=2"},
        ]
        self.assertEqual(2, len(user_search_apis._dedupe_articles(articles)))


if __name__ == "__main__":
    unittest.main()
