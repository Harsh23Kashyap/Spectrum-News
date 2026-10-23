"""Typed, JSON-serializable incremental source events for the NewsNerd UI.

Only public article fields are passed to the browser. No process environment,
internal request state, or provider credentials belong in these events.
"""

from urllib.parse import urlparse


def _source(article, *, scored=False):
    article = article if isinstance(article, dict) else {}
    source = {}
    for key in ("title", "title_original", "source", "journal", "snippet", "summary"):
        value = article.get(key)
        if isinstance(value, (str, int, float, bool)):
            source[key] = str(value)[:3000]
    url = article.get("url")
    if isinstance(url, str) and urlparse(url).scheme in ("http", "https"):
        source["url"] = url[:2048]
    groundnews = article.get("_groundnews")
    if isinstance(groundnews, dict):
        source["_groundnews"] = {
            key: str(value)[:150] for key, value in groundnews.items()
            if key in ("bias", "factuality", "country", "ownership")
            and isinstance(value, (str, int, float, bool))
        }
    if scored:
        relevance = article.get("is_relevant")
        if isinstance(relevance, bool):
            source["is_relevant"] = relevance
    return source


def make_source_discovered(article):
    return {"type": "source_discovered", "source": _source(article)}


def make_source_organized(article):
    return {"type": "source_organized", "source": _source(article)}


def make_source_scored(article):
    return {"type": "source_scored", "source": _source(article, scored=True)}


def make_sources_finalized(articles):
    return {"type": "sources_finalized", "count": len(articles or [])}
