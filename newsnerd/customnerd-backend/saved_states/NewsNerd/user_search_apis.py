import html
import os
import re
import time
import unicodedata
from difflib import SequenceMatcher
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, unquote, urlparse

import requests
from newsapi import NewsApiClient

EL_PAIS_RSS_URL = "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"
EL_PAIS_RSS_FALLBACK_URL = "https://elpais.com/rss/elpais/portada.xml"
EL_PAIS_AMERICA_RSS_URL = "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/america/portada"
EL_PAIS_INTERNACIONAL_RSS_URL = "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/internacional/portada"
EL_MUNDO_RSS_URL = "https://e00-elmundo.uecdn.es/elmundo/rss/portada.xml"
LA_VANGUARDIA_RSS_URL = "https://www.lavanguardia.com/rss/home.xml"
CLARIN_LO_ULTIMO_RSS_URL = "https://www.clarin.com/rss/lo-ultimo/"
CLARIN_POLITICA_RSS_URL = "https://www.clarin.com/rss/politica/"
CLARIN_MUNDO_RSS_URL = "https://www.clarin.com/rss/mundo/"
INFOBAE_RSS_URL = "https://www.infobae.com/arc/outboundfeeds/rss/"
LA_NACION_RSS_URL = "https://www.lanacion.com.ar/arc/outboundfeeds/rss/"
EL_ESPANOL_RSS_URL = "https://www.elespanol.com/rss/"
ELDIARIO_ES_RSS_URL = "https://www.eldiario.es/rss/"
REFORMA_RSS_URL = "https://www.reforma.com/rss/portada.xml"
SDPNOTICIAS_RSS_URL = "https://www.sdpnoticias.com/arc/outboundfeeds/rss/?outputType=xml"
EL_UNIVERSAL_RSS_URL = "https://www.eluniversal.com.mx/arc/outboundfeeds/news/?outputType=xml"
LA_TERCERA_RSS_URL = "https://www.latercera.com/arc/outboundfeeds/rss/?outputType=xml"
BIOBIOCHILE_RSS_URL = "https://www.biobiochile.cl/static/feed-rss"
BIOBIOCHILE_NEWS_SITEMAP_URL = "https://www.biobiochile.cl/news-sitemap.xml"
CNN_CHILE_RSS_URL = "https://www.cnnchile.com/_files/sitemaps/sitemap_news.xml"
DIARIO_MX_RSS_URL = "https://diario.mx/rss/feed.xml"
LIBERTAD_DIGITAL_RSS_URL = "http://rss.libertaddigital.com/libertaddigital/portada"
INFOWARS_RSS_URL = "https://www.infowars.com/rss.xml"
ZERO_HEDGE_RSS_URL = "https://feeds.feedburner.com/zerohedge/feed"
L_EQUIPE_RSS_URL = "https://www.lequipe.fr/rss/actu_rss.xml"
L_EQUIPE_RSS_FALLBACK_URL = "http://dwh.lequipe.fr/api/edito/rss?path=/"
LE_PARISIEN_RSS_URL = "https://feeds.leparisien.fr/leparisien/rss"
LE_FIGARO_RSS_URL = "https://www.lefigaro.fr/rss/figaro_actualites.xml"
LE_MONDE_RSS_URL = "https://www.lemonde.fr/rss/une.xml"
LIBERATION_RSS_URL = "https://www.liberation.fr/arc/outboundfeeds/rss/"
FRANCE24_FR_RSS_URL = "https://www.france24.com/fr/rss"
FRANCEINFO_RSS_URL = "https://www.francetvinfo.fr/titres.rss"
LA_LIBRE_RSS_URL = "https://www.lalibre.be/rss.xml"
RADIO_CANADA_FR_RSS_URL = "https://ici.radio-canada.ca/rss/4159"
TAGESSCHAU_RSS_URL = "https://www.tagesschau.de/xml/rss2"
ZEIT_ONLINE_RSS_URL = "https://newsfeed.zeit.de/index"
SUEDDEUTSCHE_RSS_URL = "https://rss.sueddeutsche.de/rss/Topthemen"
DER_SPIEGEL_RSS_URL = "https://www.spiegel.de/schlagzeilen/index.rss"
DIE_WELT_RSS_URL = "https://www.welt.de/feeds/latest.rss"
HANDELSBLATT_RSS_URL = "https://www.handelsblatt.com/contentexport/feed/schlagzeilen"
FOCUS_RSS_URL = "https://news.google.com/rss/search?q=site:focus.de&hl=de&gl=DE&ceid=DE:de"
NTV_RSS_URL = "https://www.n-tv.de/rss"
BILD_RSS_URL = "https://www.bild.de/rssfeeds/rss3-20745882,feed=alles.bild.html"
SPORT_DE_RSS_URL = "https://news.google.com/rss/search?q=site:sport.de&hl=de&gl=DE&ceid=DE:de"
NOS_RSS_URL = "https://feeds.nos.nl/nosnieuwsalgemeen"
NRC_RSS_URL = "https://www.nrc.nl/rss/"
TELEGRAAF_RSS_URL = "https://www.telegraaf.nl/rss"
TELEGRAAF_RSS_FALLBACK_URL = "https://news.google.com/rss/search?q=site:telegraaf.nl&hl=nl&gl=NL&ceid=NL:nl"
COMPACT_RSS_URL = "https://www.compact-online.de/feed/"
# Portuguese (High)
GLOBO_RSS_URL = "https://g1.globo.com/rss/g1/"
FOLHA_SP_RSS_URL = "https://feeds.folha.uol.com.br/emcimadahora/rss091.xml"
CNN_BRASIL_RSS_URL = "https://www.cnnbrasil.com.br/feed/"
# Ukrainian (High)
KYIV_POST_RSS_URL = "https://www.kyivpost.com/feed"
BABEL_UA_RSS_URL = "https://babel.ua/rss.xml"
LIGA_NET_RSS_URL = "https://www.liga.net/news/rss.xml"
RBC_UA_RSS_URL = "https://www.rbc.ua/static/rss/all.ukr.rss.xml"
TSN_UA_RSS_URL = "https://tsn.ua/rss/full.rss"
ZN_UA_RSS_URL = "https://news.google.com/rss/search?q=site:zn.ua&hl=uk&gl=UA&ceid=UA:uk"
# Russian (High)
MEDUZA_RSS_URL = "https://meduza.io/rss/all"
MEDIAZONA_RSS_URL = "https://zona.media/rss"
# English (Very High)
ABC_NEWS_RSS_URL = "https://news.google.com/rss/search?q=site:abcnews.go.com&hl=en-US&gl=US&ceid=US:en"
AP_NEWS_RSS_URL = "https://news.google.com/rss/search?q=site:apnews.com&hl=en-US&gl=US&ceid=US:en"
REUTERS_RSS_URL = "https://news.google.com/rss/search?q=site:reuters.com&hl=en-US&gl=US&ceid=US:en"
RUTLAND_HERALD_RSS_URL = "https://news.google.com/rss/search?q=site:rutlandherald.com&hl=en-US&gl=US&ceid=US:en"
CTV_NEWS_RSS_URL = "https://news.google.com/rss/search?q=site:ctvnews.ca&hl=en-US&gl=US&ceid=US:en"
# English (High)
WASHINGTON_POST_RSS_URL = "https://news.google.com/rss/search?q=site:washingtonpost.com&hl=en-US&gl=US&ceid=US:en"
HAMILTON_SPEC_RSS_URL = "https://news.google.com/rss/search?q=site:thespec.com&hl=en-US&gl=US&ceid=US:en"
INDEPENDENT_UK_RSS_URL = "https://news.google.com/rss/search?q=site:independent.co.uk&hl=en-US&gl=US&ceid=US:en"
WBAL_TOPSTORIES_RSS_URL = "https://www.wbaltv.com/topstories-rss"
STRAITS_TIMES_OPML_URL = "https://news.google.com/rss/search?q=site:straitstimes.com&hl=en-US&gl=US&ceid=US:en"
# English (Mixed)
THE_STAR_NATION_RSS_URL = "https://www.thestar.com.my/rss/News/Nation"
DAILY_EXPRESS_UK_RSS_URL = "https://news.google.com/rss/search?q=site:express.co.uk&hl=en-US&gl=US&ceid=US:en"
DAILY_MIRROR_UK_RSS_URL = "https://news.google.com/rss/search?q=site:mirror.co.uk&hl=en-US&gl=US&ceid=US:en"
INDIA_TODAY_RSS_URL = "https://news.google.com/rss/search?q=site:indiatoday.in&hl=en-US&gl=US&ceid=US:en"
TIMES_OF_INDIA_RSS_URL = "https://timesofindia.indiatimes.com/rssfeedstopstories.cms"
# English (Unknown)
SPORTSNET_RSS_URL = "https://news.google.com/rss/search?q=site:sportsnet.ca&hl=en-US&gl=US&ceid=US:en"
KULR_TV_RSS_URL = "https://news.google.com/rss/search?q=site:kulr8.com&hl=en-US&gl=US&ceid=US:en"
ECONOMIC_TIMES_RSS_URL = "https://economictimes.indiatimes.com/rssfeedstopstories.cms"
BRISBANE_TIMES_RSS_URL = "https://news.google.com/rss/search?q=site:brisbanetimes.com.au&hl=en-US&gl=US&ceid=US:en"
ENCA_RSS_URL = "https://news.google.com/rss/search?q=site:enca.com&hl=en-US&gl=US&ceid=US:en"

FACTUALITY_DEFAULT = "high_or_very_high"
GENERIC_QUERY_STOPWORDS = {
    "latest", "recent", "today", "news", "update", "updates",
    "ultimas", "ultimos", "reciente", "recientes", "hoy", "noticias",
    "dernier", "derniers", "derniere", "dernieres", "aujourdhui", "nouvelles",
    "sobre", "about", "from", "para", "with", "that", "this",
    "como", "what", "which", "cuando", "donde", "porque", "whose",
    "sur", "avec", "pour", "dans", "quoi", "quel", "quelle", "quelles", "quels",
    "neueste", "nachrichten", "aktuell", "heute", "nieuwste", "nieuws", "vandaag",
    "ostanni", "останні", "novini", "новини", "onovlennya", "оновлення",
    "последние", "новости", "обновления",
    "ukraine", "ukraina", "україна", "украина"
}
HIGH_SIGNAL_GENERIC_TERMS = {
    "super", "bowl", "world", "cup", "game", "match", "partido",
    "stadium", "stadiums", "estadio", "estadios", "football", "futbol",
    "election", "elections", "eleccion", "elecciones", "political", "politics",
    "latin", "latino", "latina", "americano", "americanos", "american", "america"
}
LATAM_INTENT_TERMS = {
    "latam", "latinoamerica", "latinoamericano", "latinoamericanos",
    "latinoamericana", "latinoamericanas", "latinamerica", "latinamerican",
    "latinamericans"
}
LATAM_MATCH_TERMS = LATAM_INTENT_TERMS | {
    "argentina", "mexico", "chile", "peru", "colombia", "brasil", "brazil",
    "ecuador", "bolivia", "uruguay", "paraguay", "venezuela", "cuba", "panama",
    "guatemala", "honduras", "nicaragua", "salvador", "dominicana", "dominican",
    "latino", "latina", "latinoamericanos", "latinoamericanas"
}

GOOGLE_NEWS_LOCALE_BY_LANGUAGE = {
    "en": ("en-US", "US", "US:en"),
    "es": ("es-419", "US", "US:es-419"),
    "fr": ("fr", "FR", "FR:fr"),
    "de": ("de", "DE", "DE:de"),
    "nl": ("nl", "NL", "NL:nl"),
    "pt": ("pt-BR", "BR", "BR:pt-419"),
    "uk": ("uk", "UA", "UA:uk"),
    "ru": ("ru", "RU", "RU:ru"),
}

SOURCE_TO_LANGUAGE_CODE = {
    "english": "en",
    "spanish": "es",
    "french": "fr",
    "german": "de",
    "dutch": "nl",
    "portuguese": "pt",
    "ukrainian": "uk",
    "russian": "ru",
}

try:
    from deep_translator import GoogleTranslator
except Exception:
    GoogleTranslator = None


class NoSourceMatchError(Exception):
    """Raised when no source is configured for the selected language and factuality."""


def _normalize_ascii(value):
    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")


def _normalize_source_language(source_language):
    value = _normalize_ascii(source_language).strip().lower()
    if value in {"es", "spanish", "espanol", "castellano"}:
        return "spanish"
    if value in {"fr", "french", "francais", "francese"}:
        return "french"
    if value in {"de", "german", "deutsch"}:
        return "german"
    if value in {"nl", "dutch", "nederlands"}:
        return "dutch"
    if value in {"pt", "portuguese", "portugues", "brasil", "brazilian_portuguese"}:
        return "portuguese"
    if value in {"uk", "ua", "ukrainian", "ukrainska", "ukrainsky"}:
        return "ukrainian"
    if value in {"ru", "russian", "russkiy"}:
        return "russian"
    return "english"


def _normalize_factuality(factuality):
    value = _normalize_ascii(factuality).strip().lower().replace(" ", "_").replace("-", "_")
    if value in {"", "default", "all", "high_or_very_high", "high+very_high"}:
        return FACTUALITY_DEFAULT
    if value in {"very_high", "veryhigh", "very"}:
        return "very_high"
    if value in {"high"}:
        return "high"
    if value in {"low"}:
        return "low"
    if value in {"very_low", "verylow"}:
        return "very_low"
    if value in {"mixed", "mix"}:
        return "mixed"
    if value in {"unknown", "unk"}:
        return "unknown"
    return FACTUALITY_DEFAULT


def _normalize_text(value):
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"\s+", " ", text).strip()


def _split_text_for_translation(text, max_chunk_size=3500):
    """
    Build translation-safe chunks with a strict upper bound.
    Handles long single-line text by splitting by sentence first, then by fixed-width blocks.
    """
    max_chunk_size = max(500, min(int(max_chunk_size or 3500), 4500))
    text_value = str(text or "")
    if not text_value:
        return []

    # Normalize whitespace but preserve intentional line breaks where available.
    lines = text_value.splitlines() or [text_value]
    segments = []
    for line in lines:
        line = str(line or "").strip()
        if not line:
            continue

        if len(line) <= max_chunk_size:
            segments.append(line)
            continue

        # First split large lines by sentence-ish boundaries.
        sentence_parts = re.split(r"(?<=[\.\!\?\;\:])\s+", line)
        for part in sentence_parts:
            part = str(part or "").strip()
            if not part:
                continue
            if len(part) <= max_chunk_size:
                segments.append(part)
                continue

            # If still too large, hard-split into fixed-size windows.
            start = 0
            while start < len(part):
                segments.append(part[start:start + max_chunk_size])
                start += max_chunk_size

    chunks = []
    current = ""
    for segment in segments:
        candidate = f"{current}\n{segment}".strip() if current else segment
        if len(candidate) <= max_chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = segment
    if current:
        chunks.append(current)
    return chunks

def _normalize_translation_text(value):
    text = str(value or "").strip().lower()
    if not text:
        return ""
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[^a-z0-9\u0400-\u04FF\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text

def _looks_untranslated_output(source_text, translated_text, target_language):
    if target_language in {"en", "auto"}:
        return False

    source_norm = _normalize_translation_text(source_text)
    translated_norm = _normalize_translation_text(translated_text)
    if not translated_norm:
        return True
    if not source_norm:
        return False

    # For Cyrillic targets, we expect visible Cyrillic output.
    if target_language in {"ru", "uk"}:
        cyrillic_chars = len(re.findall(r"[\u0400-\u04FF]", translated_text or ""))
        has_source_latin = bool(re.search(r"[A-Za-z]{3,}", source_text or ""))
        if has_source_latin and cyrillic_chars < 3:
            return True
        if cyrillic_chars >= 20:
            return False

    # Very short segments are noisy; avoid false positives.
    if len(source_norm) < 120:
        return False

    similarity = SequenceMatcher(
        None,
        source_norm[:6000],
        translated_norm[:6000],
    ).ratio()

    return similarity >= 0.90

def _translate_chunk_google_http(chunk, target_language, source_language="auto"):
    """
    Fallback Google Translate path via translate.googleapis.com.
    """
    if not chunk:
        return ""

    params = {
        "client": "gtx",
        "sl": source_language or "auto",
        "tl": target_language,
        "dt": "t",
        "q": chunk,
    }
    response = requests.get(
        "https://translate.googleapis.com/translate_a/single",
        params=params,
        timeout=20,
    )
    response.raise_for_status()
    payload = response.json()
    translated_segments = []
    if isinstance(payload, list) and payload and isinstance(payload[0], list):
        for item in payload[0]:
            if isinstance(item, list) and item and isinstance(item[0], str):
                translated_segments.append(item[0])
    return html.unescape("".join(translated_segments).strip())


def translate_text_google(text, target_language="en", source_language="auto"):
    """
    Translate text using Google Translate via deep_translator.
    Returns original text on failure.
    """
    if not text:
        return ""
    if source_language == target_language:
        return text

    translated_chunks = []
    source_candidates = [source_language or "auto", "auto"]
    if target_language in {"ru", "uk"} and re.search(r"[A-Za-z]{3,}", str(text or "")):
        source_candidates.insert(0, "en")
    source_candidates = [
        src for idx, src in enumerate(source_candidates)
        if src and src not in source_candidates[:idx]
    ]

    for chunk in _split_text_for_translation(text):
        translated_chunk = ""
        fallback_chunk = ""

        # First pass: deep_translator Google client.
        if GoogleTranslator is not None:
            for src in source_candidates:
                try:
                    translator = GoogleTranslator(source=src, target=target_language)
                    candidate = translator.translate(chunk)
                    if candidate and not fallback_chunk:
                        fallback_chunk = candidate
                    if candidate and not _looks_untranslated_output(chunk, candidate, target_language):
                        translated_chunk = candidate
                        break
                except Exception as exc:
                    print(
                        f"[GoogleTranslate] deep_translator failed "
                        f"(src={src}, tl={target_language}): {exc}"
                    )
            if translated_chunk:
                translated_chunks.append(translated_chunk)
                continue

        # Second pass: direct Google endpoint fallback.
        for src in source_candidates:
            try:
                candidate = _translate_chunk_google_http(
                    chunk,
                    target_language=target_language,
                    source_language=src,
                )
                if candidate and not fallback_chunk:
                    fallback_chunk = candidate
                if candidate and not _looks_untranslated_output(chunk, candidate, target_language):
                    translated_chunk = candidate
                    break
            except Exception as exc:
                print(
                    f"[GoogleTranslate] HTTP fallback failed "
                    f"(src={src}, tl={target_language}): {exc}"
                )

        if translated_chunk:
            translated_chunks.append(translated_chunk)
            continue

        # Last resort: keep best available translated candidate if it changed meaningfully.
        if fallback_chunk and not _looks_untranslated_output(chunk, fallback_chunk, target_language):
            translated_chunks.append(fallback_chunk)
        else:
            translated_chunks.append(chunk)

    return "\n".join(translated_chunks).strip()


def _collect_english_articles(query_list, article_counter=30):
    """
    English mode:
    Use NewsAPI and GNews (both treated as high factuality).
    """
    gnews_api_key = os.getenv("GNEWS_API_KEY")
    news_api_key = os.getenv("NEWS_API_KEY")

    gnews_url = "https://gnews.io/api/v4/search"
    newsapi = NewsApiClient(api_key=news_api_key) if news_api_key else None

    articles_collected = []
    seen_titles = set()

    _, translated_queries, _ = _prepare_queries_for_source_language(query_list, "en")

    for query in translated_queries:
        query = str(query).strip()
        if not query:
            continue

        if gnews_api_key:
            try:
                gnews_params = {
                    "q": query,
                    "lang": "en",
                    "sortby": "publishedAt",
                    "max": article_counter,
                    "token": gnews_api_key,
                }
                response = requests.get(gnews_url, params=gnews_params, timeout=20)
                response.raise_for_status()
                gnews_data = response.json()

                for article in gnews_data.get("articles", []):
                    title = article.get("title") or "Untitled"
                    if isinstance(title, str) and title not in seen_titles:
                        articles_collected.append(
                            {
                                "title": title,
                                "description": article.get("description", ""),
                                "url": article.get("url", ""),
                                "publishedAt": article.get("publishedAt", ""),
                                "source": (article.get("source") or {}).get("name", "GNews"),
                                "source_language": "en",
                                "source_factuality": "high",
                            }
                        )
                        seen_titles.add(title)

                time.sleep(1)
            except Exception as exc:
                print(f"[GNews] Error for query '{query}': {exc}")

        if newsapi:
            try:
                newsapi_response = newsapi.get_everything(
                    q=query,
                    language="en",
                    sort_by="publishedAt",
                    page_size=article_counter,
                )
                for article in newsapi_response.get("articles", []):
                    title = article.get("title")
                    if title and title not in seen_titles:
                        articles_collected.append(
                            {
                                "title": title,
                                "description": article.get("description", ""),
                                "url": article.get("url", ""),
                                "publishedAt": article.get("publishedAt", ""),
                                "source": (article.get("source") or {}).get("name", "NewsAPI"),
                                "source_language": "en",
                                "source_factuality": "high",
                            }
                        )
                        seen_titles.add(title)
            except Exception as exc:
                print(f"[NewsAPI] Error for query '{query}': {exc}")

    return articles_collected[:article_counter]


def _collect_english_rss_articles(query_list, source_profiles, article_counter=30):
    """
    English RSS mode (used for low/very_low factuality tiers).
    """
    _, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "en"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="en",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue
        output.append(
            {
                "title": item.get("title_original", ""),
                "title_original": item.get("title_original", ""),
                "description": item.get("description_original", ""),
                "description_original": item.get("description_original", ""),
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "English RSS"),
                "source_language": "en",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)
        if len(output) >= article_counter:
            break

    return output


def _dedupe_articles(articles):
    deduped = []
    seen = set()

    for article in articles or []:
        title = str(
            article.get("title_original")
            or article.get("title")
            or ""
        ).strip()
        url = str(article.get("url") or "").strip()
        key = (_normalize_text(title), url.lower())
        if not key[0] and not key[1]:
            continue
        if key in seen:
            continue
        seen.add(key)
        deduped.append(article)

    return deduped


def _collect_english_hybrid_articles(query_list, source_profiles, article_counter=30):
    """
    English hybrid mode:
    - RSS outlets are always used.
    - GNews/NewsAPI are included when present in selected high-factuality profiles.
    """
    _, translated_queries, _ = _prepare_queries_for_source_language(query_list, "en")

    rss_articles = _collect_english_rss_articles(
        translated_queries,
        source_profiles=source_profiles,
        article_counter=article_counter,
    )
    rss_articles = _dedupe_articles(rss_articles)

    selected_sources = {
        _normalize_ascii((profile or {}).get("name", "")).strip().lower()
        for profile in (source_profiles or [])
    }
    include_news_apis = bool({"gnews api", "newsapi"} & selected_sources)

    if not include_news_apis:
        return rss_articles[:article_counter]

    api_articles = _collect_english_articles(translated_queries, article_counter=article_counter)
    api_articles = _dedupe_articles(api_articles)

    if not api_articles:
        return rss_articles[:article_counter]
    if not rss_articles:
        return api_articles[:article_counter]

    # Keep RSS as primary, but reserve room so API sources are always represented.
    rss_quota = max(1, int(round(article_counter * 0.7)))
    api_quota = max(1, article_counter - rss_quota)

    merged = rss_articles[:rss_quota] + api_articles[:api_quota]
    merged = _dedupe_articles(
        merged + rss_articles[rss_quota:] + api_articles[api_quota:]
    )
    return merged[:article_counter]


def _build_query_terms(query_list):
    terms = set()
    for query in query_list:
        normalized_query = _normalize_text(query)
        if not normalized_query:
            continue
        for token in re.findall(r"[^\W_]{3,}", normalized_query, flags=re.UNICODE):
            if token in GENERIC_QUERY_STOPWORDS:
                continue
            terms.add(token)
    if any(term in LATAM_INTENT_TERMS for term in terms):
        terms.update(LATAM_MATCH_TERMS)
    return terms


def _score_item_match(searchable_text, query_terms):
    if not query_terms:
        return 0, 0, 0
    searchable_tokens = set(re.findall(r"[^\W_]{3,}", searchable_text, flags=re.UNICODE))
    base_score = sum(1 for term in query_terms if term in searchable_tokens)
    high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
    high_signal_score = sum(1 for term in high_signal_terms if term in searchable_tokens)
    latam_score = sum(1 for term in LATAM_MATCH_TERMS if term in searchable_tokens)
    return base_score, high_signal_score, latam_score


def _extract_rss_items(feed_text, source_name, source_language, source_factuality):
    items = []

    def _clean_title_from_url(url_value):
        path = urlparse(str(url_value or "")).path
        slug = (path.rstrip("/").split("/")[-1] if path else "").strip()
        slug = re.sub(r"[_-]+", " ", unquote(slug))
        slug = re.sub(r"\s+", " ", slug).strip()
        return slug[:180] if slug else ""

    def _append_item(title, description, url, published_at):
        title = (title or "").strip()
        description = (description or "").strip()
        url = (url or "").strip()
        published_at = (published_at or "").strip()
        if published_at:
            try:
                published_at = parsedate_to_datetime(published_at).isoformat()
            except Exception:
                pass
        if not (title or description or url):
            return
        items.append(
            {
                "title_original": title,
                "description_original": html.unescape(re.sub(r"<[^>]+>", " ", description)).strip(),
                "url": url,
                "publishedAt": published_at,
                "source": source_name,
                "source_language": source_language,
                "source_factuality": source_factuality,
            }
        )

    try:
        root = ET.fromstring(feed_text)
    except Exception:
        return items

    # RSS items
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        description = (item.findtext("description") or "").strip()
        url = (item.findtext("link") or "").strip()
        published_at = (item.findtext("pubDate") or "").strip()
        _append_item(title, description, url, published_at)

    # Atom entries
    atom_entries = root.findall(".//{http://www.w3.org/2005/Atom}entry") or root.findall(".//entry")
    for entry in atom_entries:
        title = (entry.findtext("{http://www.w3.org/2005/Atom}title") or entry.findtext("title") or "").strip()
        description = (
            entry.findtext("{http://www.w3.org/2005/Atom}summary")
            or entry.findtext("summary")
            or entry.findtext("{http://www.w3.org/2005/Atom}content")
            or entry.findtext("content")
            or ""
        ).strip()
        link_el = entry.find("{http://www.w3.org/2005/Atom}link") or entry.find("link")
        url = ""
        if link_el is not None:
            url = (link_el.attrib.get("href") or (link_el.text or "")).strip()
        published_at = (
            entry.findtext("{http://www.w3.org/2005/Atom}published")
            or entry.findtext("published")
            or entry.findtext("{http://www.w3.org/2005/Atom}updated")
            or entry.findtext("updated")
            or ""
        ).strip()
        _append_item(title, description, url, published_at)

    # Sitemap/news-sitemap fallback
    ns_sm = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    ns_news = "{http://www.google.com/schemas/sitemap-news/0.9}"
    sitemap_urls = root.findall(f".//{ns_sm}url") or root.findall(".//url")
    for entry in sitemap_urls:
        url = (
            entry.findtext(f"{ns_sm}loc")
            or entry.findtext("loc")
            or ""
        ).strip()
        title = (
            entry.findtext(f".//{ns_news}title")
            or entry.findtext(".//title")
            or _clean_title_from_url(url)
        ).strip()
        description = (
            entry.findtext(f".//{ns_news}keywords")
            or entry.findtext("news:keywords")
            or ""
        ).strip()
        published_at = (
            entry.findtext(f".//{ns_news}publication_date")
            or entry.findtext("lastmod")
            or ""
        ).strip()
        _append_item(title, description, url, published_at)

    return items


def _extract_opml_feed_urls(opml_text):
    urls = []
    try:
        root = ET.fromstring(opml_text)
    except Exception:
        return urls

    root_tag = str(root.tag or "").lower()
    if "opml" not in root_tag:
        return urls

    for outline in root.findall(".//outline"):
        xml_url = (outline.attrib.get("xmlUrl") or outline.attrib.get("xmlurl") or "").strip()
        if xml_url:
            urls.append(xml_url)

    seen = set()
    unique_urls = []
    for url in urls:
        if url not in seen:
            unique_urls.append(url)
            seen.add(url)
    return unique_urls


def _collect_rss_items_from_urls(rss_urls, source_name, source_language, source_factuality):
    all_items = []
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; NewsNerd/1.0; +http://127.0.0.1)",
        "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
    }
    seen_urls = set()

    for rss_url in rss_urls:
        if rss_url in seen_urls:
            continue
        seen_urls.add(rss_url)
        try:
            response = requests.get(rss_url, headers=headers, timeout=20)
            response.raise_for_status()
            # Some feeds intermittently break parser compatibility. Skip bad feeds safely.
            try:
                items = _extract_rss_items(response.text, source_name, source_language, source_factuality)
            except Exception as parse_exc:
                print(f"[RSS] Parse failed for {rss_url}. Skipping source. Error: {parse_exc}")
                continue
            if items:
                all_items.extend(items)
                continue

            # If this isn't a feed but an OPML feed directory, expand child feeds and retry.
            opml_urls = _extract_opml_feed_urls(response.text)
            for child_url in opml_urls:
                if child_url in seen_urls:
                    continue
                seen_urls.add(child_url)
                try:
                    child_resp = requests.get(child_url, headers=headers, timeout=20)
                    child_resp.raise_for_status()
                    child_items = _extract_rss_items(
                        child_resp.text, source_name, source_language, source_factuality
                    )
                    if child_items:
                        all_items.extend(child_items)
                except Exception as child_exc:
                    print(f"[RSS] Failed reading OPML child feed {child_url}: {child_exc}")
        except Exception as exc:
            print(f"[RSS] Failed reading feed {rss_url}: {exc}")

    return all_items


def _build_google_news_query_rss_url(query, source_language):
    normalized_language = str(source_language or "").strip().lower()
    locale = GOOGLE_NEWS_LOCALE_BY_LANGUAGE.get(normalized_language)
    if not locale:
        return ""
    query = str(query or "").strip()
    if not query:
        return ""
    hl, gl, ceid = locale
    return (
        "https://news.google.com/rss/search?"
        f"q={quote_plus(query)}&hl={hl}&gl={gl}&ceid={ceid}"
    )


def _collect_query_language_fallback_items(queries, source_language, source_factuality):
    fallback_urls = []
    seen = set()
    for query in queries or []:
        rss_url = _build_google_news_query_rss_url(query, source_language)
        if not rss_url or rss_url in seen:
            continue
        seen.add(rss_url)
        fallback_urls.append(rss_url)

    if not fallback_urls:
        return []

    fallback_source_name = f"Google News ({source_language})"
    return _collect_rss_items_from_urls(
        fallback_urls,
        source_name=fallback_source_name,
        source_language=source_language,
        source_factuality=source_factuality,
    )


def _prepare_queries_for_source_language(query_list, target_language):
    """
    For each user query, translate into the source language so each selected source
    language searches in its own language regardless of input language.
    """
    raw_queries = []
    translated_queries = []
    anchor_terms = []

    for query in query_list or []:
        query = str(query or "").strip()
        if not query:
            continue
        raw_queries.append(query)
        translated = translate_text_google(
            query,
            target_language=target_language,
            source_language="auto",
        )
        translated_queries.append((translated or query).strip())

        # Keep key named-entity terms (e.g., Starlink, NATO) as cross-language anchors.
        for token in re.findall(r"[A-Za-z0-9][A-Za-z0-9_-]{2,}", query):
            if token.lower() in GENERIC_QUERY_STOPWORDS:
                continue
            anchor_terms.append(token)

    query_terms = _build_query_terms(translated_queries + anchor_terms)
    return raw_queries, translated_queries, query_terms


def _article_text_for_query_match(article):
    title = (
        article.get("title_original")
        or article.get("title")
        or ""
    )
    description = (
        article.get("description_original")
        or article.get("description")
        or ""
    )
    return _normalize_text(f"{title} {description}")


def _has_query_overlap(articles, query_terms):
    if not articles:
        return False
    if not query_terms:
        return True
    for article in articles:
        searchable_text = _article_text_for_query_match(article)
        score, _hs, _ls = _score_item_match(searchable_text, query_terms)
        if score >= 1:
            return True
    return False


def _convert_query_fallback_items_to_articles(items, source_language_code):
    output = []
    seen = set()
    for item in items or []:
        title_original = str(item.get("title_original") or "").strip()
        description_original = str(item.get("description_original") or "").strip()
        url = str(item.get("url") or "").strip()
        dedup_key = (_normalize_text(title_original), url.lower())
        if dedup_key in seen:
            continue
        seen.add(dedup_key)

        if source_language_code == "en":
            title_en = title_original
            description_en = description_original
        else:
            title_en = translate_text_google(
                title_original,
                target_language="en",
                source_language=source_language_code,
            )
            description_en = translate_text_google(
                description_original,
                target_language="en",
                source_language=source_language_code,
            )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": url,
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", f"Google News ({source_language_code})"),
                "source_language": source_language_code,
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
    return output


def _score_and_rank_articles(articles, query_terms):
    if not query_terms:
        ranked = list(articles or [])
        ranked.sort(key=lambda article: article.get("publishedAt", ""), reverse=True)
        return ranked

    scored = []
    for article in articles or []:
        searchable_text = _article_text_for_query_match(article)
        score, hs, ls = _score_item_match(searchable_text, query_terms)
        scored.append((article, score, hs, ls))

    strong = [entry for entry in scored if entry[1] >= 1]
    if strong:
        strong.sort(
            key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
            reverse=True
        )
        return [article for article, _score, _hs, _ls in strong]

    fallback_rank = [entry for entry in scored]
    fallback_rank.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )
    return [article for article, _score, _hs, _ls in fallback_rank]


def _ensure_query_recall_articles(
    articles,
    query_list,
    normalized_source,
    normalized_factuality,
    article_counter,
):
    source_language_code = SOURCE_TO_LANGUAGE_CODE.get(normalized_source, "en")
    _raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, source_language_code
    )

    deduped_articles = _dedupe_articles(articles or [])
    if deduped_articles and _has_query_overlap(deduped_articles, query_terms):
        ranked_articles = _score_and_rank_articles(deduped_articles, query_terms)
        return ranked_articles[:article_counter]

    fallback_factuality = (
        "high" if normalized_factuality == FACTUALITY_DEFAULT else normalized_factuality
    )
    fallback_items = _collect_query_language_fallback_items(
        translated_queries or query_list,
        source_language=source_language_code,
        source_factuality=fallback_factuality,
    )
    fallback_articles = _convert_query_fallback_items_to_articles(
        fallback_items, source_language_code
    )

    merged_articles = _dedupe_articles(deduped_articles + fallback_articles)
    ranked_articles = _score_and_rank_articles(merged_articles, query_terms)
    return ranked_articles[:article_counter]


def _collect_spanish_articles(query_list, source_profiles, article_counter=30):
    """
    Spanish mode:
    Pull from selected Spanish RSS sources and translate content fields to English
    for downstream processing.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "es"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="es",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    requires_latam_match = any(term in LATAM_INTENT_TERMS for term in query_terms)
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits
            and (not require_high_signal or hs >= 1)
            and (not requires_latam_match or ls >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1
                and (not require_high_signal or hs >= 1)
                and (not requires_latam_match or ls >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[3], pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="es"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="es"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "Spanish RSS"),
                "source_language": "es",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_french_articles(query_list, source_profiles, article_counter=30):
    """
    French mode:
    Pull from selected French RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "fr"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="fr",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="fr"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="fr"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "French RSS"),
                "source_language": "fr",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_german_articles(query_list, source_profiles, article_counter=30):
    """
    German mode:
    Pull from selected German RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "de"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="de",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="de"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="de"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "German RSS"),
                "source_language": "de",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_dutch_articles(query_list, source_profiles, article_counter=30):
    """
    Dutch mode:
    Pull from selected Dutch RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "nl"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="nl",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="nl"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="nl"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "Dutch RSS"),
                "source_language": "nl",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_portuguese_articles(query_list, source_profiles, article_counter=30):
    """
    Portuguese mode:
    Pull from selected Portuguese RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "pt"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="pt",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="pt"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="pt"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "Portuguese RSS"),
                "source_language": "pt",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_ukrainian_articles(query_list, source_profiles, article_counter=30):
    """
    Ukrainian mode:
    Pull from selected Ukrainian RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "uk"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="uk",
                source_factuality=profile["factuality"],
            )
        )

    fallback_query_seed = translated_queries or raw_queries
    fallback_query_items = _collect_query_language_fallback_items(
        fallback_query_seed,
        source_language="uk",
        source_factuality="high",
    )
    if fallback_query_items:
        all_items.extend(fallback_query_items)

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            if not fallback_query_items:
                fallback_query_items = _collect_query_language_fallback_items(
                    fallback_query_seed,
                    source_language="uk",
                    source_factuality="high",
                )

            if fallback_query_items:
                fallback_scored = []
                for item in fallback_query_items:
                    searchable_text = _normalize_text(
                        f"{item.get('title_original', '')} {item.get('description_original', '')}"
                    )
                    score, hs, ls = _score_item_match(searchable_text, query_terms)
                    if score >= 1:
                        fallback_scored.append((item, score, hs, ls))
                if fallback_scored:
                    fallback_scored.sort(
                        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
                        reverse=True
                    )
                    filtered_items = fallback_scored

        if not filtered_items and query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="uk"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="uk"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "Ukrainian RSS"),
                "source_language": "uk",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _collect_russian_articles(query_list, source_profiles, article_counter=30):
    """
    Russian mode:
    Pull from selected Russian RSS sources and translate content fields to English
    for downstream synthesis/relevance.
    """
    raw_queries, translated_queries, query_terms = _prepare_queries_for_source_language(
        query_list, "ru"
    )

    all_items = []
    for profile in source_profiles:
        all_items.extend(
            _collect_rss_items_from_urls(
                profile["urls"],
                source_name=profile["name"],
                source_language="ru",
                source_factuality=profile["factuality"],
            )
        )

    if not all_items:
        return []

    scored_items = []
    for item in all_items:
        searchable_text = _normalize_text(
            f"{item.get('title_original', '')} {item.get('description_original', '')}"
        )
        match_score, high_signal_score, latam_score = _score_item_match(searchable_text, query_terms)
        scored_items.append((item, match_score, high_signal_score, latam_score))

    filtered_items = []
    if query_terms:
        strict_min_hits = 2 if len(query_terms) >= 3 else 1
        high_signal_terms = {t for t in query_terms if t not in HIGH_SIGNAL_GENERIC_TERMS}
        require_high_signal = len(high_signal_terms) >= 2
        filtered_items = [
            (item, score, hs, ls)
            for item, score, hs, ls in scored_items
            if score >= strict_min_hits and (not require_high_signal or hs >= 1)
        ]
        if not filtered_items:
            filtered_items = [
                (item, score, hs, ls)
                for item, score, hs, ls in scored_items
                if score >= 1 and (not require_high_signal or hs >= 1)
            ]
    else:
        filtered_items = scored_items

    if not filtered_items:
        if query_terms:
            return []
        filtered_items = [(item, 0, 0, 0) for item in all_items]

    filtered_items.sort(
        key=lambda pair: (pair[2], pair[1], pair[0].get("publishedAt", "")),
        reverse=True
    )

    seen_keys = set()
    output = []
    for item, _score, _hs, _ls in filtered_items:
        dedup_key = (item.get("title_original", ""), item.get("url", ""))
        if dedup_key in seen_keys:
            continue

        title_original = item.get("title_original", "")
        description_original = item.get("description_original", "")

        title_en = translate_text_google(
            title_original, target_language="en", source_language="ru"
        )
        description_en = translate_text_google(
            description_original, target_language="en", source_language="ru"
        )

        output.append(
            {
                "title": title_en or title_original,
                "title_original": title_original,
                "description": description_en or description_original,
                "description_original": description_original,
                "url": item.get("url", ""),
                "publishedAt": item.get("publishedAt", ""),
                "source": item.get("source", "Russian RSS"),
                "source_language": "ru",
                "source_factuality": item.get("source_factuality", "unknown"),
            }
        )
        seen_keys.add(dedup_key)

        if len(output) >= article_counter:
            break

    return output


def _dedupe_source_profiles(source_profiles):
    deduped = []
    index_by_key = {}
    for profile in source_profiles or []:
        name = str((profile or {}).get("name") or "").strip()
        factuality = str((profile or {}).get("factuality") or "").strip().lower()
        urls = [str(url).strip() for url in (profile or {}).get("urls", []) if str(url).strip()]
        if not name or not factuality:
            continue

        key = (_normalize_ascii(name).lower(), factuality)
        if key not in index_by_key:
            index_by_key[key] = len(deduped)
            deduped.append({"name": name, "factuality": factuality, "urls": []})

        target = deduped[index_by_key[key]]
        existing = set(target["urls"])
        for url in urls:
            if url not in existing:
                target["urls"].append(url)
                existing.add(url)

    return deduped


def _select_source_profiles(source_language, factuality):
    if source_language == "english":
        very_high_profiles = [
            {"name": "ABC News", "factuality": "very_high", "urls": [ABC_NEWS_RSS_URL]},
            {"name": "Associated Press", "factuality": "very_high", "urls": [AP_NEWS_RSS_URL]},
            {"name": "Reuters", "factuality": "very_high", "urls": [REUTERS_RSS_URL]},
            {"name": "Rutland Herald", "factuality": "very_high", "urls": [RUTLAND_HERALD_RSS_URL]},
            {"name": "CTV News", "factuality": "very_high", "urls": [CTV_NEWS_RSS_URL]},
        ]
        high_profiles = [
            {"name": "The Washington Post", "factuality": "high", "urls": [WASHINGTON_POST_RSS_URL]},
            {"name": "The Hamilton Spectator", "factuality": "high", "urls": [HAMILTON_SPEC_RSS_URL]},
            {"name": "The Independent", "factuality": "high", "urls": [INDEPENDENT_UK_RSS_URL]},
            {"name": "WBAL-TV", "factuality": "high", "urls": [WBAL_TOPSTORIES_RSS_URL]},
            {"name": "The Straits Times", "factuality": "high", "urls": [STRAITS_TIMES_OPML_URL]},
            {"name": "GNews API", "factuality": "high", "urls": []},
            {"name": "NewsAPI", "factuality": "high", "urls": []},
        ]
        mixed_profiles = [
            {"name": "The Star (MY)", "factuality": "mixed", "urls": [THE_STAR_NATION_RSS_URL]},
            {"name": "Daily Express (UK)", "factuality": "mixed", "urls": [DAILY_EXPRESS_UK_RSS_URL]},
            {"name": "Daily Mirror (UK)", "factuality": "mixed", "urls": [DAILY_MIRROR_UK_RSS_URL]},
            {"name": "India Today", "factuality": "mixed", "urls": [INDIA_TODAY_RSS_URL]},
            {"name": "Times of India", "factuality": "mixed", "urls": [TIMES_OF_INDIA_RSS_URL]},
        ]
        unknown_profiles = [
            {"name": "Sportsnet", "factuality": "unknown", "urls": [SPORTSNET_RSS_URL]},
            {"name": "KULR-TV", "factuality": "unknown", "urls": [KULR_TV_RSS_URL]},
            {"name": "The Economic Times", "factuality": "unknown", "urls": [ECONOMIC_TIMES_RSS_URL]},
            {"name": "Brisbane Times", "factuality": "unknown", "urls": [BRISBANE_TIMES_RSS_URL]},
            {"name": "eNCA", "factuality": "unknown", "urls": [ENCA_RSS_URL]},
        ]
        low_profiles = [
            {"name": "Zero Hedge", "factuality": "low", "urls": [ZERO_HEDGE_RSS_URL]},
        ]
        very_low_profiles = [
            {"name": "InfoWars", "factuality": "very_low", "urls": [INFOWARS_RSS_URL]},
        ]

        if factuality == "very_high":
            return very_high_profiles
        if factuality == "high":
            return high_profiles
        if factuality == "mixed":
            return mixed_profiles
        if factuality == "unknown":
            return unknown_profiles
        if factuality == "low":
            return low_profiles
        if factuality == "very_low":
            return very_low_profiles
        return very_high_profiles + high_profiles

    if source_language == "portuguese":
        high_profiles = [
            {"name": "Globo", "factuality": "high", "urls": [GLOBO_RSS_URL]},
            {"name": "Folha de S.Paulo", "factuality": "high", "urls": [FOLHA_SP_RSS_URL]},
            {"name": "CNN Brasil", "factuality": "high", "urls": [CNN_BRASIL_RSS_URL]},
        ]
        if factuality == "high":
            return high_profiles
        if factuality in {"very_high", "mixed", "unknown", "low", "very_low"}:
            return []
        return high_profiles

    if source_language == "ukrainian":
        high_profiles = [
            {"name": "Kyiv Post", "factuality": "high", "urls": [KYIV_POST_RSS_URL]},
            {"name": "babel.ua", "factuality": "high", "urls": [BABEL_UA_RSS_URL]},
            {"name": "liga.net", "factuality": "high", "urls": [LIGA_NET_RSS_URL]},
            {"name": "rbc.ua", "factuality": "high", "urls": [RBC_UA_RSS_URL]},
            {"name": "TSN.ua", "factuality": "high", "urls": [TSN_UA_RSS_URL]},
            {"name": "ZN.UA", "factuality": "high", "urls": [ZN_UA_RSS_URL]},
        ]
        if factuality == "high":
            return high_profiles
        if factuality in {"very_high", "mixed", "unknown", "low", "very_low"}:
            return []
        return high_profiles

    if source_language == "russian":
        high_profiles = [
            {"name": "Meduza", "factuality": "high", "urls": [MEDUZA_RSS_URL]},
            {"name": "Mediazona", "factuality": "high", "urls": [MEDIAZONA_RSS_URL]},
        ]
        if factuality == "high":
            return high_profiles
        if factuality in {"very_high", "mixed", "unknown", "low", "very_low"}:
            return []
        return high_profiles

    if source_language == "spanish":
        very_high_profiles = [
            {
                "name": "El Pais",
                "factuality": "very_high",
                "urls": [
                    EL_PAIS_RSS_URL,
                    EL_PAIS_AMERICA_RSS_URL,
                    EL_PAIS_INTERNACIONAL_RSS_URL,
                    EL_PAIS_RSS_FALLBACK_URL,
                ],
            }
        ]
        high_profiles = [
            {"name": "El Mundo", "factuality": "high", "urls": [EL_MUNDO_RSS_URL]},
            {"name": "La Vanguardia", "factuality": "high", "urls": [LA_VANGUARDIA_RSS_URL]},
            {
                "name": "Clarin",
                "factuality": "high",
                "urls": [CLARIN_LO_ULTIMO_RSS_URL, CLARIN_POLITICA_RSS_URL, CLARIN_MUNDO_RSS_URL],
            },
            {"name": "Infobae", "factuality": "high", "urls": [INFOBAE_RSS_URL]},
            {"name": "La Nacion", "factuality": "high", "urls": [LA_NACION_RSS_URL]},
            {"name": "El Espanol", "factuality": "high", "urls": [EL_ESPANOL_RSS_URL]},
            {"name": "eldiario.es", "factuality": "high", "urls": [ELDIARIO_ES_RSS_URL]},
            {"name": "Reforma", "factuality": "high", "urls": [REFORMA_RSS_URL]},
            {"name": "El Universal", "factuality": "high", "urls": [EL_UNIVERSAL_RSS_URL]},
            {"name": "La Tercera", "factuality": "high", "urls": [LA_TERCERA_RSS_URL]},
            {
                "name": "BioBioChile",
                "factuality": "high",
                "urls": [BIOBIOCHILE_RSS_URL, BIOBIOCHILE_NEWS_SITEMAP_URL],
            },
            {"name": "CNN Chile", "factuality": "high", "urls": [CNN_CHILE_RSS_URL]},
            {"name": "Diario.mx", "factuality": "high", "urls": [DIARIO_MX_RSS_URL]},
        ]
        mixed_profiles = [
            {"name": "Libertad Digital", "factuality": "mixed", "urls": [LIBERTAD_DIGITAL_RSS_URL]},
            {"name": "SDPNoticias", "factuality": "mixed", "urls": [SDPNOTICIAS_RSS_URL]},
        ]

        if factuality == "very_high":
            return very_high_profiles
        if factuality == "high":
            return high_profiles
        if factuality == "mixed":
            return mixed_profiles
        if factuality == "unknown":
            return []
        if factuality in {"low", "very_low"}:
            return []
        return very_high_profiles + high_profiles

    if source_language == "french":
        very_high_profiles = [
            {"name": "Le Parisien", "factuality": "very_high", "urls": [LE_PARISIEN_RSS_URL]},
            {"name": "Le Monde", "factuality": "very_high", "urls": [LE_MONDE_RSS_URL]},
            {"name": "Liberation", "factuality": "very_high", "urls": [LIBERATION_RSS_URL]},
            {"name": "France24 (FR)", "factuality": "very_high", "urls": [FRANCE24_FR_RSS_URL]},
        ]
        high_profiles = [
            {"name": "Le Figaro", "factuality": "high", "urls": [LE_FIGARO_RSS_URL]},
            {"name": "franceinfo.fr", "factuality": "high", "urls": [FRANCEINFO_RSS_URL]},
            {"name": "La Libre", "factuality": "high", "urls": [LA_LIBRE_RSS_URL]},
            {"name": "Radio-Canada (FR)", "factuality": "high", "urls": [RADIO_CANADA_FR_RSS_URL]},
        ]
        unknown_profiles = [
            {"name": "L'Equipe", "factuality": "unknown", "urls": [L_EQUIPE_RSS_FALLBACK_URL, L_EQUIPE_RSS_URL]},
        ]

        if factuality == "very_high":
            return very_high_profiles
        if factuality == "high":
            return high_profiles
        if factuality == "unknown":
            return unknown_profiles
        if factuality == "mixed":
            return []
        if factuality in {"low", "very_low"}:
            return []
        return very_high_profiles + high_profiles

    if source_language == "german":
        if factuality == "very_high":
            return [
                {"name": "Tagesschau", "factuality": "very_high", "urls": [TAGESSCHAU_RSS_URL]},
                {"name": "ZEIT Online", "factuality": "very_high", "urls": [ZEIT_ONLINE_RSS_URL]},
                {"name": "Sueddeutsche Zeitung", "factuality": "very_high", "urls": [SUEDDEUTSCHE_RSS_URL]},
            ]
        if factuality == "high":
            return [
                {"name": "Der Spiegel", "factuality": "high", "urls": [DER_SPIEGEL_RSS_URL]},
                {"name": "Die Welt", "factuality": "high", "urls": [DIE_WELT_RSS_URL]},
                {"name": "Handelsblatt", "factuality": "high", "urls": [HANDELSBLATT_RSS_URL]},
                {"name": "Focus.de", "factuality": "high", "urls": [FOCUS_RSS_URL]},
                {"name": "n-tv.de", "factuality": "high", "urls": [NTV_RSS_URL]},
            ]
        if factuality == "low":
            return []
        if factuality == "very_low":
            return [
                {"name": "COMPACT", "factuality": "very_low", "urls": [COMPACT_RSS_URL]},
            ]
        if factuality == "mixed":
            return [
                {"name": "Bild", "factuality": "mixed", "urls": [BILD_RSS_URL]},
            ]
        if factuality == "unknown":
            return [
                {"name": "sport.de", "factuality": "unknown", "urls": [SPORT_DE_RSS_URL]},
            ]

        return [
            {"name": "Tagesschau", "factuality": "very_high", "urls": [TAGESSCHAU_RSS_URL]},
            {"name": "ZEIT Online", "factuality": "very_high", "urls": [ZEIT_ONLINE_RSS_URL]},
            {"name": "Sueddeutsche Zeitung", "factuality": "very_high", "urls": [SUEDDEUTSCHE_RSS_URL]},
            {"name": "Der Spiegel", "factuality": "high", "urls": [DER_SPIEGEL_RSS_URL]},
            {"name": "Die Welt", "factuality": "high", "urls": [DIE_WELT_RSS_URL]},
            {"name": "Handelsblatt", "factuality": "high", "urls": [HANDELSBLATT_RSS_URL]},
            {"name": "Focus.de", "factuality": "high", "urls": [FOCUS_RSS_URL]},
            {"name": "n-tv.de", "factuality": "high", "urls": [NTV_RSS_URL]},
        ]

    if source_language == "dutch":
        if factuality == "very_high":
            return [
                {"name": "NOS", "factuality": "very_high", "urls": [NOS_RSS_URL]},
                {"name": "NRC Handelsblad", "factuality": "very_high", "urls": [NRC_RSS_URL]},
            ]
        if factuality == "high":
            return [
                {
                    "name": "De Telegraaf",
                    "factuality": "high",
                    "urls": [TELEGRAAF_RSS_URL, TELEGRAAF_RSS_FALLBACK_URL],
                },
            ]
        if factuality in {"mixed", "unknown"}:
            return []
        if factuality in {"low", "very_low"}:
            return []

        return [
            {"name": "NOS", "factuality": "very_high", "urls": [NOS_RSS_URL]},
            {"name": "NRC Handelsblad", "factuality": "very_high", "urls": [NRC_RSS_URL]},
            {
                "name": "De Telegraaf",
                "factuality": "high",
                "urls": [TELEGRAAF_RSS_URL, TELEGRAAF_RSS_FALLBACK_URL],
            },
        ]

    return []


def _build_no_source_message(source_language, factuality):
    if source_language == "english":
        return (
            "No English source is configured for the selected factuality filter. "
            "Supported tiers are: default (high + very high), very high, high, mixed, unknown, low, very low."
        )
    if source_language == "german" and factuality == "low":
        return (
            "No German source is configured under 'low' factuality yet. "
            "Please choose 'very low', 'very high', 'high', 'mixed', 'unknown', or the default option."
        )
    if source_language == "german" and factuality == "very_low":
        return (
            "No German articles were retrieved from the configured 'very low' source at this time. "
            "Please try a broader query or a different factuality option."
        )
    if source_language == "spanish" and factuality == "unknown":
        return (
            "No Spanish source is configured under 'unknown' factuality yet. "
            "Please choose 'very high', 'high', 'mixed', or the default option."
        )
    if source_language == "spanish" and factuality in {"low", "very_low"}:
        return (
            "No Spanish source is configured under this factuality tier yet. "
            "Please choose 'very high', 'high', 'mixed', or the default option."
        )
    if source_language == "french" and factuality == "mixed":
        return (
            "No French source is configured under 'mixed' factuality yet. "
            "Please choose 'very high', 'high', 'unknown', or the default option."
        )
    if source_language == "french" and factuality in {"low", "very_low"}:
        return (
            "No French source is configured under this factuality tier yet. "
            "Please choose 'very high', 'high', 'unknown', or the default option."
        )
    if source_language == "dutch" and factuality == "mixed":
        return (
            "No Dutch source is configured under 'mixed' factuality yet. "
            "Please choose 'very high', 'high', or the default option."
        )
    if source_language == "dutch" and factuality == "unknown":
        return (
            "No Dutch source is configured under 'unknown' factuality yet. "
            "Please choose 'very high', 'high', or the default option."
        )
    if source_language == "dutch" and factuality in {"low", "very_low"}:
        return (
            "No Dutch source is configured under this factuality tier yet. "
            "Please choose 'very high', 'high', or the default option."
        )
    if source_language == "portuguese" and factuality != "high":
        return (
            "No Portuguese source is configured under this factuality tier yet. "
            "Please choose 'high' or the default option."
        )
    if source_language == "ukrainian" and factuality != "high":
        return (
            "No Ukrainian source is configured under this factuality tier yet. "
            "Please choose 'high' or the default option."
        )
    if source_language == "russian" and factuality != "high":
        return (
            "No Russian source is configured under this factuality tier yet. "
            "Please choose 'high' or the default option."
        )

    return "No sources are configured for the selected language and factuality filter."


def collect_articles(query_list, article_counter=30, source_language="english", factuality=FACTUALITY_DEFAULT):
    """
    Fetch and aggregate articles based on source language and factuality.

    Spanish sources:
    - very_high: El Pais
    - high: El Mundo + La Vanguardia + Clarin + Infobae + La Nacion + El Espanol +
      eldiario.es + Reforma + El Universal + La Tercera + BioBioChile + CNN Chile + Diario.mx
    - mixed: Libertad Digital + SDPNoticias
    - default (high_or_very_high): El Pais + all high Spanish outlets

    French sources:
    - very_high: Le Parisien + Le Monde + Liberation + France24 (FR)
    - high: Le Figaro + franceinfo.fr + La Libre + Radio-Canada (FR)
    - unknown: L'Equipe
    - default (high_or_very_high): very_high + high French outlets
    - mixed: currently unsupported

    German sources:
    - very_high: Tagesschau + ZEIT Online + Sueddeutsche Zeitung
    - high: Der Spiegel + Die Welt + Handelsblatt + Focus.de + n-tv.de
    - mixed: Bild
    - unknown: sport.de
    - default (high_or_very_high): very_high + high

    Dutch sources:
    - very_high: NOS + NRC Handelsblad
    - high: De Telegraaf
    - default (high_or_very_high): very_high + high
    - mixed / unknown: currently unsupported

    Portuguese sources:
    - high: Globo + Folha de S.Paulo + CNN Brasil
    - default (high_or_very_high): high Portuguese outlets
    - other tiers: currently unsupported

    Ukrainian sources:
    - high: Kyiv Post + babel.ua + liga.net + rbc.ua + TSN.ua + ZN.UA
    - default (high_or_very_high): high Ukrainian outlets
    - other tiers: currently unsupported

    Russian sources:
    - high: Meduza + Mediazona
    - default (high_or_very_high): high Russian outlets
    - other tiers: currently unsupported

    English sources:
    - very_high: ABC News + Associated Press + Reuters + Rutland Herald + CTV News
    - high: Washington Post + Hamilton Spectator + The Independent + WBAL-TV + Straits Times + GNews API + NewsAPI
    - mixed: The Star (MY) + Daily Express (UK) + Daily Mirror (UK) + India Today + Times of India
    - unknown: Sportsnet + KULR-TV + Economic Times + Brisbane Times + eNCA
    - low: Zero Hedge
    - very_low: InfoWars
    - default (high_or_very_high): very_high + high
    """
    normalized_source = _normalize_source_language(source_language)
    normalized_factuality = _normalize_factuality(factuality)

    source_profiles = _dedupe_source_profiles(
        _select_source_profiles(normalized_source, normalized_factuality)
    )
    if not source_profiles:
        raise NoSourceMatchError(_build_no_source_message(normalized_source, normalized_factuality))

    if normalized_source == "spanish":
        articles = _collect_spanish_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "french":
        articles = _collect_french_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "german":
        articles = _collect_german_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "dutch":
        articles = _collect_dutch_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "portuguese":
        articles = _collect_portuguese_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "ukrainian":
        articles = _collect_ukrainian_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )
    if normalized_source == "russian":
        articles = _collect_russian_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )

    if normalized_source == "english":
        articles = _collect_english_hybrid_articles(
            query_list,
            source_profiles=source_profiles,
            article_counter=article_counter,
        )
        return _ensure_query_recall_articles(
            articles,
            query_list,
            normalized_source,
            normalized_factuality,
            article_counter,
        )

    articles = _collect_english_articles(query_list, article_counter=article_counter)
    return _ensure_query_recall_articles(
        articles,
        query_list,
        normalized_source,
        normalized_factuality,
        article_counter,
    )
