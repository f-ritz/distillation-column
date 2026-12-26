"""
Chemical Database - PubChem Search + Local Caching
No hardcoded chemicals. Searches real database and caches results locally.
Supports PyInstaller frozen executables.
"""

import json
import os
import sys
from typing import List, Dict, Optional, Tuple
import pubchempy as pcp
import numpy as np


def _get_base_dir() -> str:
    """Get base directory for bundled data (works in dev and PyInstaller onefile)."""
    if getattr(sys, 'frozen', False):
        # Running in a PyInstaller bundle
        return sys._MEIPASS
    return os.path.dirname(__file__)


def _get_writable_cache_path() -> str:
    """Return a writable location for the chemicals cache (user home to survive updates)."""
    try:
        cache_dir = os.path.join(os.path.expanduser("~"), ".fugk")
        os.makedirs(cache_dir, exist_ok=True)
        return os.path.join(cache_dir, "chemicals_cache.json")
    except Exception:
        # Fallback next to script (may be read-only in bundle)
        return os.path.join(_get_base_dir(), "chemicals_cache.json")


CACHE_FILE = os.path.join(_get_base_dir(), "chemicals_cache.json")
WRITABLE_CACHE_FILE = _get_writable_cache_path()


def _load_cache() -> dict:
    # Try writable user cache first, then bundled
    for path in (WRITABLE_CACHE_FILE, CACHE_FILE):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                continue
    return {}


def _save_cache(cache: dict):
    target = WRITABLE_CACHE_FILE
    try:
        with open(target, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"Cache save failed: {e}")


_cache = _load_cache()


def search_chemicals(query: str, limit: int = 15) -> List[Dict]:
    """
    Search chemicals using PubChem.
    - Primary search: by name (supports partial/substring matches via PubChem + local cache augmentation).
    - If the query looks like a CAS number (contains '-' or is numeric), we also search the 'cas' namespace.
    - Results include IUPAC name (preferred), formula, MW, and CAS when available.
    - The dropdown in the GUI shows rich info (name + formula + CAS) so you know exactly what is being added.
    - Local cache ensures previously discovered chemicals appear in substring searches even offline.
    """
    query = query.strip()
    if not query:
        return []

    q_lower = query.lower()

    # Get direct results for this query (cache or PubChem)
    direct_results = []
    if q_lower in _cache:
        direct_results = _cache[q_lower]
    else:
        try:
            compounds = []
            # Always try name search (good for partial names, IUPAC, common names, synonyms)
            compounds.extend(pcp.get_compounds(query, "name"))

            # If it looks like a CAS (dashes or mostly digits), also search CAS namespace explicitly
            looks_like_cas = '-' in query or (query.replace('-', '').isdigit() and len(query.replace('-', '')) >= 5)
            if looks_like_cas:
                try:
                    compounds.extend(pcp.get_compounds(query, "cas"))
                except Exception:
                    pass

            # Dedup by CID
            seen_cids = set()
            unique_compounds = []
            for comp in compounds:
                if comp.cid not in seen_cids:
                    seen_cids.add(comp.cid)
                    unique_compounds.append(comp)

            direct_results = []
            for comp in unique_compounds[:limit]:
                name = comp.iupac_name or (comp.synonyms[0] if comp.synonyms else query.title())
                cas = None
                try:
                    if getattr(comp, 'cas', None):
                        cas = comp.cas[0] if isinstance(comp.cas, (list, tuple)) and comp.cas else comp.cas
                except Exception:
                    pass
                direct_results.append({
                    "name": name,
                    "cid": comp.cid,
                    "formula": comp.molecular_formula,
                    "mw": comp.molecular_weight,
                    "cas": cas
                })

            if direct_results:
                _cache[q_lower] = direct_results
                _save_cache(_cache)

        except Exception as e:
            print(f"PubChem search error for '{query}': {e}")
            direct_results = []

    # Augment with previously cached chemicals that contain the query string (substring support)
    augmented = list(direct_results)
    seen = set()
    for r in direct_results:
        key = r.get("cid") or r.get("name", "").lower()
        seen.add(key)

    for cached_list in _cache.values():
        for r in cached_list:
            name_lower = r.get("name", "").lower()
            if q_lower in name_lower:
                key = r.get("cid") or name_lower
                if key not in seen:
                    seen.add(key)
                    augmented.append(r)

    # Sort: prefix matches first, then other contains
    def sort_key(r):
        name_lower = r.get("name", "").lower()
        if name_lower.startswith(q_lower):
            return (0, name_lower)
        elif q_lower in name_lower:
            return (1, name_lower)
        else:
            return (2, name_lower)

    augmented.sort(key=sort_key)

    return augmented[:limit]


