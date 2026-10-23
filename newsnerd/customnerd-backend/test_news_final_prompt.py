"""Checks that the final-answer prompt is written for news, not for medical research.

Run: python -m unittest test_news_final_prompt
"""
import unittest

import openai_prompts as p


class NewsFinalPromptTests(unittest.TestCase):
    def test_no_medical_or_study_rules(self):
        text = p.FINAL_RESPONSE_PROMPT.lower()
        for phrase in ("dosage", "animal stud", "demographics", "peer-reviewed", "ama_citation", "healthcare"):
            self.assertNotIn(phrase, text)

    def test_no_minimum_article_count(self):
        text = p.FINAL_RESPONSE_PROMPT.lower()
        self.assertNotIn("at least 5 articles", text)
        self.assertIn("fewer than five", text)

    def test_asks_for_common_points_and_differences(self):
        text = p.FINAL_RESPONSE_PROMPT
        self.assertIn("What the sources agree on", text)
        self.assertIn("Where reports differ", text)
        self.assertIn("Open questions", text)

    def test_forbids_outside_facts(self):
        self.assertIn("Do not add outside facts", p.FINAL_RESPONSE_PROMPT)

    def test_other_prompts_still_present(self):
        for name in ("GENERAL_QUERY_PROMPT", "DISCLAIMER_TEXT", "RELEVANCE_CLASSIFIER_PROMPT"):
            self.assertTrue(getattr(p, name).strip())


if __name__ == "__main__":
    unittest.main()
