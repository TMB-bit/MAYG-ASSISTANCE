"""Automatic discovery and selection of verifiably free OpenAI-compatible models."""
from __future__ import annotations

import json
import random
import urllib.error
import urllib.request


def _zero_price(value):
    try:
        return float(value) == 0.0
    except (TypeError, ValueError):
        return False


def parse_free_models(payload):
    """Return only models whose input AND output prices are explicitly zero."""
    items = payload.get("data", []) if isinstance(payload, dict) else []
    result = []
    for item in items:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        pricing = item.get("pricing")
        if not isinstance(pricing, dict):
            continue
        if _zero_price(pricing.get("prompt")) and _zero_price(pricing.get("completion")):
            result.append(str(item["id"]))
    return sorted(set(result))


def discover_free_models(base_url, api_key, timeout=20):
    """Query a provider's OpenAI-compatible /models endpoint; fail closed."""
    if not base_url or not api_key:
        return []
    request = urllib.request.Request(
        base_url.rstrip("/") + "/models",
        headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
        return []
    return parse_free_models(payload)


def choose_random(models, exclude=()):
    available = [model for model in models if model not in set(exclude)]
    return random.choice(available) if available else None
