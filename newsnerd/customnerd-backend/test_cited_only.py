import helper_functions as h
articles = [
    {"title": "Publisher A reports the vote", "title_original": "Publisher A reports the vote", "source": "A", "url": "https://example.com/a"},
    {"title": "Publisher B covers another matter", "title_original": "Publisher B covers another matter", "source": "B", "url": "https://example.com/b"},
]
originals = h._resolve_canonical_article_url, h._extract_thumbnail_from_url, h._resolve_article_page_from_search
try:
    h._resolve_canonical_article_url = lambda url: url
    h._extract_thumbnail_from_url = lambda url: ''
    h._resolve_article_page_from_search = lambda *args, **kwargs: ''
    cited = h.print_referenced_articles('Answer [1].\nReferences:\n[1] "Publisher A reports the vote." A. https://example.com/a', articles)
    assert len(cited) == 1 and cited[0]['title'] == articles[0]['title'], cited
    uncited = h.print_referenced_articles('No article supports this answer.', articles)
    assert uncited == [], uncited
    print('cited-only reference gate PASS')
finally:
    h._resolve_canonical_article_url, h._extract_thumbnail_from_url, h._resolve_article_page_from_search = originals
