"""Evidence-quality gate for ADDED articles (applied before the critic). Pure functions, never raise.
Each article is kept or rejected with a reason, so a per-answer trace can show what was dropped and why.
Checks: relevance (distinctive query words), freshness, source quality (low-value domains), near-duplicate stories (wire copies)."""
import re
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime

LOW_QUALITY = ("blogspot.", "wordpress.", "medium.com", "pinterest.", "quora.", "reddit.", "facebook.", "x.com", "twitter.", "tiktok.",
               "youtube.", "slideshare.", "scribd.", "prnewswire", "businesswire", "globenewswire", "einpresswire", "openpr.")
WIRES = ("ap", "associated press", "reuters", "afp", "pti", "ians", "upi", "bloomberg")
STOP = set("over about after with from that this have been were will into says said what when where which their they them than then also more most news latest".split())


def _parse_date(s):
    s = (s or "").strip()
    if not s:
        return None
    for f in (lambda x: parsedate_to_datetime(x), lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")),
              lambda x: datetime.strptime(x[:15], "%Y%m%dT%H%M%S")):
        try:
            d = f(s)
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except Exception:
            continue
    return None


def _toks(text):
    return [t for t in dict.fromkeys(re.findall(r"[a-z0-9]{4,}", (text or "").lower())) if t not in STOP]


def entities(question):
    """Named things in the question: capitalised words that are not the first word. Returns 5-char stems."""
    words = re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", question or "")
    out = []
    for i, w in enumerate(words):
        if not (w[0].isupper() and len(w) > 3 and w.lower() not in STOP):
            continue
        if i == 0 and not (len(words) > 1 and words[1][0].isupper()):  # first word counts only inside a multi-word name
            continue
        out.append(w.lower()[:5])
    return out


def _text(article, *fields):
    """Read collector aliases without coercing malformed objects into evidence."""
    return next((article[k] for k in fields if isinstance(article.get(k), str) and article[k].strip()), "")


def mentions_entity(article, question):
    """True when the question names no entity, or the article mentions at least one of them."""
    ents = entities(question)
    if not ents:
        return True
    text = (_text(article, "title", "title_original") + " " + _text(article, "summary", "abstract", "description")).lower()
    return any(e in text for e in ents)


def relevance(article, question):
    """Share of distinctive question words (5-char stems) found in title+summary. Title hits count double."""
    q = _toks(question)
    if not q:
        return 0.0
    title = _text(article, "title", "title_original").lower(); summ = _text(article, "summary", "abstract", "description").lower()
    hit = sum((2 if t[:5] in title else 1 if t[:5] in summ else 0) for t in q)
    return min(1.0, hit / (2.0 * len(q)) * 2)


def story_key(article):
    """Near-duplicate key: title minus outlet suffix, lowercased, all distinctive words."""
    t = re.sub(r"\s[-|]\s[^-|]{2,40}$", "", _text(article, "title", "title_original")).lower()
    return " ".join(_toks(t))


def _low_quality_host(host):
    for blocked in LOW_QUALITY:
        label = blocked.rstrip('.')
        if '.' in label:
            if host == label or host.endswith('.' + label):
                return True
        elif label in host.split('.'):
            return True
    return False


def assess(articles, question, max_age_days=30, min_relevance=0.34, now=None):
    """Returns (kept, rejected). rejected items are dicts with title, url and reason."""
    kept, rejected, seen = [], [], {}
    now = now or datetime.now(timezone.utc)
    for a in articles:
        if not isinstance(a, dict):
            rejected.append(dict(title="", url="", source="", reason="invalid article record"))
            continue
        try:
            url = _text(a, "url", "link")
            host = (urlparse(url).hostname or "").lower()
            d = _parse_date(_text(a, "published", "publishedAt", "published_at", "date"))
            reason = None
            if _low_quality_host(host):
                reason = "low-quality source"
            elif d and d - now > timedelta(days=1):
                reason = "future publication date"
            elif d and now - d > timedelta(days=max_age_days):
                reason = "stale (%d days old)" % (now - d).days
            elif not mentions_entity(a, question):
                reason = "does not mention the named subject"
            elif relevance(a, question) < min_relevance:
                reason = "weakly related to the question"
            else:
                k = story_key(a)
                if k and k in seen:
                    reason = "duplicate of an already kept story"
                elif k:
                    seen[k] = True
            if reason:
                rejected.append(dict(title=_text(a, "title", "title_original"), url=url,
                                     source=_text(a, "source"), reason=reason))
            else:
                kept.append(a)
        except Exception:
            rejected.append(dict(title=_text(a, "title", "title_original"),
                                 url=_text(a, "url", "link"), source=_text(a, "source"),
                                 reason="invalid article record"))
    return kept, rejected
