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


class EnglishPublicMediaProviderTest(unittest.TestCase):
    def test_default_english_sources_include_direct_public_media_feeds(self):
        profiles = user_search_apis._select_source_profiles("english", "high_or_very_high")
        by_name = {profile["name"]: profile for profile in profiles}

        expected_urls = {
            "NPR": "https://feeds.npr.org/1001/rss.xml",
            "PBS NewsHour": "https://www.pbs.org/newshour/feeds/rss/headlines",
            "ProPublica": "https://www.propublica.org/feeds/propublica/main",
        }
        for name, url in expected_urls.items():
            self.assertIn(name, by_name)
            self.assertEqual("very_high", by_name[name]["factuality"])
            self.assertIn(url, by_name[name]["urls"])
            self.assertNotIn("news.google.com", url)

    def test_explicit_very_high_selection_keeps_public_media(self):
        profiles = user_search_apis._select_source_profiles("english", "very_high")
        names = {profile["name"] for profile in profiles}
        self.assertTrue({"NPR", "PBS NewsHour", "ProPublica"}.issubset(names))


if __name__ == "__main__":
    unittest.main()
