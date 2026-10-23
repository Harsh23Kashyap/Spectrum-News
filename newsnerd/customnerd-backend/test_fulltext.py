import fulltext

def test_unwrap_bing():
    u = "https://www.bing.com/news/apiclick.aspx?ref=x&url=https%3A%2F%2Fexample.com%2Fa&c=1"
    assert fulltext.unwrap_bing(u) == "https://example.com/a"

def test_unwrap_passthrough():
    assert fulltext.unwrap_bing("https://example.com/a") == "https://example.com/a"

def test_extract_paragraphs():
    p = "This is a long enough paragraph about the subject of the article. " * 3
    html = f"<html><body><nav>menu</nav><article><p>{p}</p><p>short</p></article><footer>f</footer></body></html>"
    t = fulltext.extract_text(html)
    assert "menu" not in t and "short" not in t and "long enough" in t

def test_google_redirect_skipped():
    assert fulltext.fetch_text("https://news.google.com/rss/articles/abc") == ""
