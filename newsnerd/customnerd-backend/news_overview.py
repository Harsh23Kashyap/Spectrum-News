"""Source breadth and timeline block for NewsNerd answers.

Pure function over the article list already used for the final answer.
No network calls. The lean table is a small static starting point, not a rating service.
"""
from datetime import datetime

# Optional, coarse, editable. Unlisted outlets are shown without a tag.
OUTLET_LEAN = {
    "reuters": "center", "associated press": "center", "ap news": "center", "bbc": "center",
    "the guardian": "left", "msnbc": "left", "cnn": "left", "huffpost": "left",
    "fox news": "right", "new york post": "right", "ny post": "right", "washington times": "right",
    "wall street journal": "center-right", "the hill": "center",
}


def _parse(value):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _date(article):
    return _parse(article.get("publishedAt") or article.get("date") or article.get("published_at"))


def lean_for(source):
    return OUTLET_LEAN.get(str(source or "").strip().lower(), "")


def build_source_overview(articles, include_lean=True):
    """Return a markdown block, or "" when there are no articles."""
    arts = [a for a in (articles or []) if isinstance(a, dict)]
    if not arts:
        return ""
    outlets = {}
    for a in arts:
        name = str(a.get("source") or "").strip() or "Unknown source"
        info = outlets.setdefault(name, {"n": 0, "lang": set()})
        info["n"] += 1
        if a.get("source_language"):
            info["lang"].add(str(a["source_language"]).strip().lower())
    lines = ["**Sources and timeline**",
             f"- {len(arts)} article{'s' if len(arts) != 1 else ''} from {len(outlets)} outlet{'s' if len(outlets) != 1 else ''}"]
    parts = []
    for name in sorted(outlets):
        info = outlets[name]
        tags = sorted(info["lang"])
        lean = lean_for(name) if include_lean else ""
        if lean:
            tags.append(lean)
        label = f"{name} ({', '.join(tags)})" if tags else name
        if info["n"] > 1:
            label += f" x{info['n']}"
        parts.append(label)
    lines.append("- Outlets: " + "; ".join(parts))
    langs = sorted({l for i in outlets.values() for l in i["lang"]})
    if len(langs) > 1:
        lines.append("- Languages: " + ", ".join(langs))
    dated = sorted(((d, a) for a in arts for d in [_date(a)] if d), key=lambda p: p[0])
    if dated:
        first, last = dated[0], dated[-1]
        fmt = lambda d: d.strftime("%b %d, %Y %H:%M") if (d.hour or d.minute) else d.strftime("%b %d, %Y")
        lines.append(f"- First reported: {fmt(first[0])} ({first[1].get('source') or 'Unknown source'})")
        lines.append(f"- Last updated: {fmt(last[0])} ({last[1].get('source') or 'Unknown source'})")
        if len(dated) < len(arts):
            lines.append(f"- {len(arts) - len(dated)} article(s) had no usable date")
    else:
        lines.append("- Dates: none of the articles carried a usable date")
    return "\n".join(lines)
