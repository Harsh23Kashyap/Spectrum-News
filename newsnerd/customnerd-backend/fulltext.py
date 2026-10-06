"""Pure-python article text extractor (no lynx). Used only when NEWSNERD_AGENTIC=1."""
import re, urllib.request, urllib.parse
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (compatible; NewsNerd/1.0)"
_DROP = ["script", "style", "nav", "header", "footer", "aside", "form", "noscript", "svg", "iframe"]


def unwrap_bing(url: str) -> str:
    """Bing News links carry the publisher URL in the `url=` query param."""
    try:
        p = urllib.parse.urlparse(url)
        if p.netloc.endswith("bing.com") and "/news/apiclick" in p.path or p.path.startswith("/news/apiclick"):
            q = urllib.parse.parse_qs(p.query)
            if q.get("url"):
                return q["url"][0]
    except Exception:
        pass
    return url


def extract_text(html: str, max_chars: int = 6000) -> str:
    soup = BeautifulSoup(html or "", "lxml")
    for t in soup(_DROP):
        t.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in root.find_all("p")]
    paras = [p for p in paras if len(p) > 60]
    text = "\n".join(paras)
    return re.sub(r"[ \t]+", " ", text)[:max_chars]


def fetch_text(url: str, timeout: int = 8) -> str:
    url = unwrap_bing(url)
    if not url or "news.google.com" in url:
        return ""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            if "html" not in (r.headers.get("Content-Type") or ""):
                return ""
            html = r.read(1_500_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except Exception:
        return ""
    text = extract_text(html)
    return text if len(text) >= 300 else ""
