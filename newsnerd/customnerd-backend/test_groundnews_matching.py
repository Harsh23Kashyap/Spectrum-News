"""Offline outlet identity checks. No network or model calls."""
import unittest
from unittest.mock import patch

import groundnews_loader as loader


class OutletMatchingTests(unittest.TestCase):
    def setUp(self):
        self.dataset = {
            'bbc news': {'factuality': 'Very High', 'groundnews_id': 24},
            'cnn': {'factuality': 'Very High', 'groundnews_id': 31},
            'cnn brasil': {'factuality': 'High', 'groundnews_id': 90},
            'abc news': {'factuality': 'Very High', 'groundnews_id': 3},
            'abc': {'factuality': 'High', 'groundnews_id': 59},
            'abc australia': {'factuality': 'High', 'groundnews_id': 60},
            'the new york times': {'groundnews_id': 2},
            'the washington post': {'groundnews_id': 1},
            'fox news': {'groundnews_id': 32},
        }
        self.patcher = patch.object(loader, '_dataset', self.dataset)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_unknown_or_partial_names_have_no_badge(self):
        for name in ['News', 'BBC Newsroom', 'CNN fake', 'brasil', 'a', 'news from nowhere']:
            with self.subTest(name=name):
                self.assertIsNone(loader.get_outlet_trust(name))

    def test_missing_or_blank_source_has_no_badge(self):
        for name in [None, '', '   ', '\t', 123, {'name': 'BBC'}]:
            with self.subTest(name=name):
                self.assertIsNone(loader.get_outlet_trust(name))

    def test_exact_names_and_prefixes(self):
        for name in ['BBC News', ' bbc news ', 'News from BBC News', 'News about BBC News']:
            self.assertEqual(loader.get_outlet_trust(name)['groundnews_id'], 24)

    def test_aliases_resolve_only_to_named_outlets(self):
        for name, expected in [('BBC', 24), ('NYT', 2), ('WaPo', 1), ('Fox', 32)]:
            self.assertEqual(loader.get_outlet_trust(name)['groundnews_id'], expected)

    def test_similar_outlets_keep_their_own_ratings(self):
        for name, expected in [('ABC', 59), ('ABC News', 3), ('ABC Australia', 60), ('CNN', 31), ('CNN Brasil', 90)]:
            self.assertEqual(loader.get_outlet_trust(name)['groundnews_id'], expected)

    def test_alias_cannot_fall_back_to_similar_outlet(self):
        del self.dataset['bbc news']
        self.dataset['bbc newsroom'] = {'groundnews_id': 999}
        self.assertIsNone(loader.get_outlet_trust('BBC'))

    def test_results_do_not_mutate_cached_ratings(self):
        first = loader.get_outlet_trust('BBC')
        first['factuality'] = 'changed'
        self.assertEqual(loader.get_outlet_trust('BBC')['factuality'], 'Very High')

    def test_changed_source_clears_stale_badge(self):
        article = loader.annotate_article({'source': 'BBC News'})
        article['source'] = 'Unknown newsroom'
        self.assertNotIn('_groundnews', loader.annotate_article(article))

    def test_missing_source_clears_stale_badge(self):
        self.assertNotIn('_groundnews', loader.annotate_article({'_groundnews': {'groundnews_id': 24}}))


if __name__ == '__main__':
    unittest.main()
