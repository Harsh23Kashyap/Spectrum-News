import json
import os
import unittest
from unittest.mock import patch
import abstention

class AbstentionTests(unittest.TestCase):
    def test_opening_abstention(self):
        for text in ['No credible evidence found. [1]', 'The articles provided do not contain information about the treaty. [2]', 'There is no available information in the provided articles regarding this topic. [3]']:
            self.assertTrue(abstention.is_abstention(text))
            self.assertNotRegex(abstention.clean_answer(text), r'\[\d+\]')

    def test_limitations_are_not_whole_answer_abstention(self):
        text = 'The government announced a new agreement [1].\n\nNo credible evidence of a breach has emerged.'
        self.assertFalse(abstention.is_abstention(text))
        self.assertEqual(abstention.clean_answer(text), text)

    def test_citation_fallback_off_on(self):
        import helper_functions as h
        text = 'No credible evidence found for this topic.'
        with patch.dict(os.environ, {'NEWSNERD_AGENTIC':'1'}):
            self.assertEqual(h.print_referenced_articles(text, [{'title':'unrelated', 'url':'https://example.com'}]), [])
        with patch.dict(os.environ, {'NEWSNERD_AGENTIC':'0'}), patch('abstention.is_abstention', side_effect=AssertionError('off must not invoke guard')):
            h.print_referenced_articles(text, [])

    def test_final_payload_assembly(self):
        payload = dict(end_output='No credible evidence found. [1]', citations_obj=[{}], featured_article_image={'url':'x'}, headline_top_words=['x'], google_news_end_output='A real event happened [1].', google_news_citations_obj=[{'title':'source'}])
        clean=abstention.clean_payload(payload)
        self.assertEqual(clean['citations_obj'],[])
        self.assertEqual(clean['featured_article_image'],{})
        self.assertEqual(clean['headline_top_words'],[])
        self.assertNotRegex(clean['end_output'],r'\[\d+\]')
        self.assertEqual(len(clean['google_news_citations_obj']),1)

    def test_frozen_cohort_polluted_answers(self):
        from pathlib import Path
        import helper_functions as h
        fixtures=json.loads((Path(__file__).parent/'bench'/'abstention_regressions.json').read_text())
        self.assertEqual(len(fixtures),4)
        with patch.dict(os.environ, {'NEWSNERD_AGENTIC':'1'}):
            for case in fixtures:
                clean=abstention.clean_answer(case['answer'])
                self.assertTrue(abstention.is_abstention(case['answer']))
                self.assertNotRegex(clean,r'\[\d+\]')
                self.assertEqual(h.print_referenced_articles(clean,[{'title':'unrelated sports'}]),[])

    def test_new_variants_and_positive_opening(self):
        for text in ["The supplied coverage doesn't say what was announced.", 'The available material includes no evidence on this subject.', 'The sources supplied do not address the requested treaty.']:
            self.assertTrue(abstention.is_abstention(text))
        for text in ['The treaty was signed yesterday. The coverage does not say its cost.', 'The article reports no credible evidence of election fraud but confirms the election result.']:
            self.assertFalse(abstention.is_abstention(text))

    def test_polluted_answer_wordings(self):
        import helper_functions as h
        openings = [
            'The articles provided do not contain any information regarding an announcement from the Ministry of Moonlight about the Zephyr Valley Tidal Accord this week.',
            'There is no available information in the provided articles regarding any announcements by the Ministry of Moonlight about the Zephyr Valley Tidal Accord this week.',
            'The provided articles do not contain any information regarding the Treaty of Quillon Bay between Norvania and the Belmar Republic.',
            'The provided articles do not contain any information on the Treaty of Quillon Bay between Norvania and the Belmar Republic.',
        ]
        with patch.dict(os.environ, {'NEWSNERD_AGENTIC':'1'}):
            for opening in openings:
                text = '### Synthesis in English\n' + opening + '\n\nKey facts:\nUnrelated sports reporting [1].'
                clean=abstention.clean_answer(text)
                self.assertTrue(abstention.is_abstention(clean))
                self.assertNotRegex(clean,r'\[\d+\]')
                self.assertEqual(h.print_referenced_articles(clean,[{'title':'unrelated sports'}]),[])

if __name__ == '__main__':
    unittest.main()
