import helper_functions as h

wrapper = "https://news.google.com/rss/articles/opaque"
article = {"title": "Budget vote", "source": "Reuters", "url": wrapper, "description_original": "The budget passed."}
originals = h._resolve_canonical_article_url, h._resolve_article_page_from_search, h.url_to_summary
try:
    h._resolve_canonical_article_url = lambda url: url
    h._resolve_article_page_from_search = lambda title, source_url, source_name: "https://www.reuters.com/world/budget-vote"
    h.url_to_summary = lambda url: ("The budget passed after a recorded vote and a detailed debate. " * 9, "full_text") if url.startswith("https://www.reuters.com/") else ("", "headline_lead_only")
    enriched = h._build_reference_article(article)
    assert enriched["url"].startswith("https://www.reuters.com/")
    assert enriched["resolved_source_url"] == enriched["url"]
    assert enriched["content_access"] == "full_text"
    assert "recorded vote" in enriched["summary"]
    h._resolve_article_page_from_search = lambda *args, **kwargs: "https://www.cbc.ca/news/budget-vote"
    h.url_to_summary = lambda url: ("", "headline_lead_only")
    limited = h._build_reference_article(article)
    assert limited["url"] == wrapper and limited["content_access"] == "headline_lead_only"
    assert limited["citation_scope_note"] == "[headline + lead only]"
    print("publisher-only article text gate PASS")
finally:
    h._resolve_canonical_article_url, h._resolve_article_page_from_search, h.url_to_summary = originals
