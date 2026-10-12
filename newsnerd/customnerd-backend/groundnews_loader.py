"""Ground News source-trust loader.

Reads the latest groundnews_v2 JSONL dataset and exposes a fast lookup:
outlet name -> {bias, factuality, ownership, source_url}.

The integration with newsnerd:
- Loaded once on first call (singleton)
- Outlet names from newsnerd's collect_articles() ("Reuters", "BBC News", ...)
  are normalized (strip "News from " prefix, lower, strip) and looked up
- Returned dict has 4 fields: bias, factuality, ownership, source_url
  (None if the outlet isn't in the dataset, or the value wasn't rated)

Path resolution:
- Default: <repo>/Task 2/Cleaned Dataset/Final Dataset/Dataset runs/groundnews_final_8.jsonl
- Override via env var NEWSNERD_GROUNDNEWS_JSONL

The loader never raises — if the file is missing or malformed, it logs and
returns an empty dataset. The integration degrades gracefully: articles
just don't get a _groundnews field.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional


_DEFAULT_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_JSONL = (
    _DEFAULT_REPO_ROOT
    / "Task 2"
    / "Cleaned Dataset"
    / "Final Dataset"
    / "Dataset runs"
    / "groundnews_final_8.jsonl"
)


def _resolve_path() -> Path:
    explicit = os.getenv("NEWSNERD_GROUNDNEWS_JSONL", "").strip()
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = Path(__file__).resolve().parent / p
        return p
    return _DEFAULT_JSONL


def _normalize_outlet_name(name: str) -> str:
    if not name:
        return ""
    n = name.strip()
    for prefix in ("News from ", "News about ", "News sources in "):
        if n.startswith(prefix):
            n = n[len(prefix):]
            break
    return n.lower().strip()


def _load_dataset() -> Dict[str, Dict[str, Any]]:
    path = _resolve_path()
    if not path.exists():
        logging.warning(f"[groundnews] dataset not found at {path}; trust badges disabled")
        return {}
    out: Dict[str, Dict[str, Any]] = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as e:
                    logging.warning(f"[groundnews] skipping malformed line: {e}")
                    continue
                if not isinstance(rec, dict):
                    logging.warning("[groundnews] skipping non-object record")
                    continue
                if rec.get("final_status") != "success":
                    continue
                outlet = rec.get("outlet")
                if not isinstance(outlet, str) or not outlet.strip():
                    continue
                key = _normalize_outlet_name(outlet)
                if not key:
                    continue
                media_bias = rec.get("media_bias")
                factuality = rec.get("factuality")
                out[key] = {
                    "bias": media_bias.get("average") or None if isinstance(media_bias, dict) else None,
                    "factuality": factuality.get("average") or None if isinstance(factuality, dict) else None,
                    "ownership": rec.get("ownership") or None,
                    "source_url": rec.get("url") or None,
                    "groundnews_id": rec.get("id"),
                }
        logging.info(f"[groundnews] loaded {len(out)} outlet records from {path}")
    except Exception as e:
        logging.error(f"[groundnews] failed to read {path}: {e}; trust badges disabled")
        return {}
    return out


_lock = threading.Lock()
_dataset: Optional[Dict[str, Dict[str, Any]]] = None
_load_error: Optional[str] = None


def _get_dataset() -> Dict[str, Dict[str, Any]]:
    global _dataset, _load_error
    if _dataset is not None:
        return _dataset
    with _lock:
        if _dataset is None:
            try:
                _dataset = _load_dataset()
            except Exception as e:
                _load_error = str(e)
                _dataset = {}
    return _dataset


def get_outlet_trust(name: str) -> Optional[Dict[str, Any]]:
    """Return the trust dict for an outlet name, or None if not in the dataset.

    Tries multiple normalization passes:
    1. Exact lower-case match on the input
    2. Strip "News from " / "News about " / "News sources in " prefix
    3. Substring fallback: if the input is contained in any outlet name, return that one
       (helps with "BBC" matching "BBC News")
    """
    if not name:
        return None
    ds = _get_dataset()
    if not ds:
        return None
    n = _normalize_outlet_name(name)
    if n in ds:
        return ds[n]
    if n in ("bbc", "cnn", "nyt", "wapo", "fox"):
        for k in ds.keys():
            if k.startswith(n + " ") or k == n:
                return ds[k]
    for k, v in ds.items():
        if n in k or k in n:
            return v
    return None


def get_outlet_trust_or_empty(name: str) -> Dict[str, Any]:
    """Same as get_outlet_trust but always returns a dict (empty if not found)."""
    return get_outlet_trust(name) or {}


def dataset_stats() -> Dict[str, Any]:
    """Return summary stats for the loaded dataset. Useful for /health-style checks."""
    ds = _get_dataset()
    with_bias = sum(1 for v in ds.values() if v.get("bias"))
    with_fact = sum(1 for v in ds.values() if v.get("factuality"))
    with_owner = sum(1 for v in ds.values() if v.get("ownership"))
    return {
        "total_outlets": len(ds),
        "with_bias_rating": with_bias,
        "with_factuality_rating": with_fact,
        "with_ownership": with_owner,
        "source_path": str(_resolve_path()),
        "load_error": _load_error,
    }


def annotate_article(article: Dict[str, Any], source_name_attr: str = "source") -> Dict[str, Any]:
    """Add a _groundnews field to an article dict if the source is in the dataset.

    Mutates and returns the dict. Does nothing if source_name_attr is missing
    or the dataset is empty.
    """
    name = article.get(source_name_attr)
    trust = get_outlet_trust(name)
    if trust:
        article["_groundnews"] = trust
    return article
