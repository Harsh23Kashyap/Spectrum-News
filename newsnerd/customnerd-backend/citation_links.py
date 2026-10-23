"""Keep article links separate from RSS publisher metadata and image lookup URLs."""
from urllib.parse import urlsplit
import ipaddress


def article_candidate(url):
    value=str(url or '').strip()
    try:
        p=urlsplit(value)
        if p.scheme not in ('http','https') or not p.hostname:
            return False
        host = p.hostname.lower().rstrip('.')
        if p.username or p.password or host == 'localhost' or host.endswith('.localhost'):
            return False
        if host.startswith('news.google.com.'):
            return False
        try:
            if not ipaddress.ip_address(host).is_global:
                return False
        except ValueError:
            pass
        # Feed <source url> and image search often supply a publisher root.
        if p.path.strip('/').lower() in ('','index.html','index.htm','index.php','home','homepage'):
            return False
        return True
    except ValueError:
        return False


def citation_url(original, resolved=''):
    """Use a non-homepage resolved candidate, otherwise retain exact feed link.

    A Google News feed link is a usable unresolved link, not proof we resolved
    the publisher article. Never substitute a guessed homepage to look resolved.
    """
    original=str(original or '').strip();resolved=str(resolved or '').strip()
    if article_candidate(resolved):
        return resolved
    return original if article_candidate(original) else ''


def apply(payload, original):
    selected=citation_url(original,payload.get('resolved_source_url'))
    payload['url']=selected
    payload['resolved_source_url']=selected
    payload['citation_link_status']='feed_link_unresolved' if urlsplit(selected).hostname=='news.google.com' else ('article_candidate' if selected else 'unavailable')
    return payload
