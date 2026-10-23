import unittest
from news_overview import build_source_overview, lean_for
import openai_prompts as p

A = [
    {"title": "t1", "source": "Reuters", "publishedAt": "2026-10-03T09:15:00Z", "source_language": "english"},
    {"title": "t2", "source": "Asahi", "publishedAt": "2026-10-04T01:00:00Z", "source_language": "japanese"},
    {"title": "t3", "source": "Reuters", "publishedAt": "2026-10-05", "source_language": "english"},
    {"title": "t4", "source": "NY Post", "publishedAt": ""},
]


class Overview(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(build_source_overview([]), "")
        self.assertEqual(build_source_overview(None), "")

    def test_counts_and_outlets(self):
        t = build_source_overview(A)
        self.assertIn("4 articles from 3 outlets", t)
        self.assertIn("Reuters (english, center) x2", t)
        self.assertIn("Asahi (japanese)", t)
        self.assertIn("NY Post (right)", t)

    def test_timeline(self):
        t = build_source_overview(A)
        self.assertIn("First reported: Oct 03, 2026 09:15 (Reuters)", t)
        self.assertIn("Last updated: Oct 05, 2026 (Reuters)", t)
        self.assertIn("1 article(s) had no usable date", t)

    def test_no_dates(self):
        t = build_source_overview([{"source": "X"}])
        self.assertIn("none of the articles carried a usable date", t)
        self.assertIn("1 article from 1 outlet", t)

    def test_lean_optional(self):
        self.assertNotIn("center", build_source_overview(A, include_lean=False))
        self.assertEqual(lean_for("Unlisted Paper"), "")


class PromptV2(unittest.TestCase):
    def test_sections(self):
        for s in ("Key facts", "Where reports differ", "Timeline", "direct quote", "Do not invent quotes"):
            self.assertIn(s, p.FINAL_RESPONSE_PROMPT)

    def test_still_news(self):
        t = p.FINAL_RESPONSE_PROMPT.lower()
        for w in ("dosage", "animal stud", "healthcare"):
            self.assertNotIn(w, t)
        self.assertNotIn("at least 5 articles", t)


if __name__ == "__main__":
    unittest.main()
