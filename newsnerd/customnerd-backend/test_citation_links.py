import json,os,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
import citation_links as links
class CitationTests(unittest.TestCase):
    def test_root_is_not_article(self):
        for url in ['https://www.jurist.org','https://energynews.pro/','https://a.test/index.html','https://a.test/?utm_source=rss','javascript:alert(1)','not a URL']:
            self.assertFalse(links.article_candidate(url))
    def test_preserve_feed_and_real_article(self):
        feed='https://news.google.com/rss/articles/real-id?oc=5'
        self.assertEqual(links.citation_url(feed,'https://www.jurist.org'),feed)
        article='https://www.jurist.org/news/2026/10/story'
        self.assertEqual(links.citation_url(feed,article),article)
        self.assertEqual(links.citation_url('https://a.test/', 'https://a.test/'),'')
    def test_three_selected_pools_real_helper(self):
        import helper_functions as h
        rows=json.loads(Path(__file__).with_name('bench').joinpath('citation_link_regressions.json').read_text())
        with patch.dict(os.environ,NEWSNERD_AGENTIC='1',NEWSNERD_SELECTIVE_HEAVY='1'),patch.object(h,'_resolve_canonical_article_url',side_effect=lambda x:x),patch.object(h,'_extract_thumbnail_from_url',return_value=''),patch.object(h,'_resolve_article_page_from_search',return_value='https://wrong.test/'):
            for row in rows:
                evidence=row['evidence']
                with self.subTest(n=row['n']),patch('escalation_live.selected_for',return_value=evidence):
                    got=h.print_referenced_articles(row['answer'],[{'title':'wrong stale','url':'https://wrong.test'}])
                    self.assertEqual([x['title'] for x in got],[x['title'] for x in evidence])
                    self.assertEqual(len(got),len(evidence))
                    for article,cite in zip(evidence,got):
                        expected=links.citation_url(article.get('url'),article.get('resolved_source_url'))
                        self.assertEqual(cite['url'],expected)
                        self.assertTrue(links.article_candidate(cite['url']))
    def test_image_search_cannot_swap_click_target(self):
        import helper_functions as h
        feed='https://news.google.com/rss/articles/id'
        evidence=[{'title':'Test story','url':feed,'resolved_source_url':'https://publisher.test/'}]
        with patch.dict(os.environ,NEWSNERD_AGENTIC='1',NEWSNERD_SELECTIVE_HEAVY='0'),patch.object(h,'_resolve_canonical_article_url',side_effect=lambda x:x),patch.object(h,'_extract_thumbnail_from_url',side_effect=lambda url:'https://image.test/photo.jpg' if url=='https://wrong.test/another-story' else ''),patch.object(h,'_resolve_article_page_from_search',return_value='https://wrong.test/another-story'):
            got=h.print_referenced_articles('[1] "Test story"',evidence)
            self.assertEqual(got[0]['url'],feed)
            self.assertEqual(got[0]['citation_link_status'],'feed_link_unresolved')
    def test_redirect_to_homepage_retains_original(self):
        import helper_functions as h
        feed='https://news.google.com/rss/articles/id'
        with patch.dict(os.environ,NEWSNERD_AGENTIC='1'),patch.object(h.requests,'head',return_value=MagicMock(url='https://publisher.test/')),patch.object(h.requests,'get',return_value=MagicMock(url='https://publisher.test/')):
            self.assertEqual(h._resolve_canonical_article_url(feed),feed)
    def test_legacy_behavior_unchanged(self):
        import helper_functions as h
        with patch.dict(os.environ,NEWSNERD_AGENTIC='0'),patch.object(h,'_resolve_canonical_article_url',side_effect=lambda x:x),patch.object(h,'_extract_thumbnail_from_url',return_value='https://image.test/x.jpg'):
            got=h.print_referenced_articles('[1] "Test story"',[{'title':'Test story','url':'https://news.google.com/rss/articles/id','resolved_source_url':'https://publisher.test/'}])
            self.assertEqual(got[0]['url'],'https://publisher.test/')
if __name__=='__main__':unittest.main()
