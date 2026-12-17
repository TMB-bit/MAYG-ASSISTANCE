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
        if not (_zero_price(pricing.get("prompt")) and _zero_price(pricing.get("completion"))):
            continue

        model_id = str(item["id"])
        # Keep the SMS engine focused on text-generation models. Some providers
        # expose audio/music-only models in /models with zero pricing; they fail
        # ordinary text chat requests (for example, Lyria audio generation).
        lowered = model_id.lower()
        # Some free catalogs include tool-call-only models. They reject ordinary
        # chat requests unless the caller supplies a tools array, which MAYG does
        # not use for SMS or Playground. Exclude those, plus non-chat media models.
        if any(marker in lowered for marker in (
            "toolcall", "tool-call", "tool_call", "function-call-only", "function_call_only",
            "lyria", "text-to-speech", "text_to_speech", "tts-", "speech-generation",
            "audio-generation", "music-generation", "video-generation", "image-generation",
            "embedding", "embed-",
        )):
            continue

        architecture = item.get("architecture")
        if isinstance(architecture, dict):
            inputs = architecture.get("input_modalities")
            if isinstance(inputs, list) and inputs:
                if "text" not in [str(value).lower() for value in inputs]:
                    continue
            outputs = architecture.get("output_modalities")
            if isinstance(outputs, list) and outputs:
                if "text" not in [str(value).lower() for value in outputs]:
                    continue

        result.append(model_id)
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
