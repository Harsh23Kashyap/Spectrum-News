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

    def test_old_polluted_answers(self):
        import helper_functions as h
        with patch.dict(os.environ, {'NEWSNERD_AGENTIC':'1'}):
            for tag in ['ft_on2', 'ft_off2']:
                for n in ['9','10']:
                    path = '/tmp/nn/bench_out/%s/%s.json' % (tag,n)
                    if not os.path.exists(path):
                        continue
                    r=json.load(open(path))['result']
                    clean=abstention.clean_answer(r['end_output'])
                    self.assertNotRegex(clean, r'\[\d+\]')
                    self.assertEqual(h.print_referenced_articles(clean,r['citations_obj']),[])

if __name__ == '__main__':
    unittest.main()
