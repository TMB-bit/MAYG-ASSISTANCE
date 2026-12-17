"""Provider model catalogs; catalog availability never implies free eligibility."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request

from .providers import PROVIDERS, configured_provider_credentials


def _has_explicit_zero_prices(item: dict) -> bool:
    pricing = item.get("pricing")
    if not isinstance(pricing, dict):
        return False
    try:
        return float(pricing.get("prompt")) == 0.0 and float(pricing.get("completion")) == 0.0
    except (TypeError, ValueError):
        return False


def _model_rows(provider_id: str, payload: object, free_tier_enabled: bool = False) -> list[dict]:
    rows = []
    if not isinstance(payload, dict):
        return rows
    if provider_id == "gemini":
        source = payload.get("models", [])
        for item in source:
            if not isinstance(item, dict):
                continue
            methods = item.get("supportedGenerationMethods", [])
            if "generateContent" not in methods:
                continue
            name = str(item.get("name", "")).strip()
            if name.startswith("models/"):
                name = name[7:]
            if name:
                free = _has_explicit_zero_prices(item) or bool(free_tier_enabled)
                rows.append({"model": name, "free_verified": free,
                             "pricing": "explicit_zero" if _has_explicit_zero_prices(item) else ("provider_free_tier" if free else "unverified")})
        return rows
    if provider_id == "cloudflare":
        source = payload.get("result", [])
        for item in source:
            if not isinstance(item, dict):
                continue
            task = str(item.get("task", "")).lower().replace("_", " ")
            if task and "text generation" not in task and "text-generation" not in task:
                continue
            name = str(item.get("name") or item.get("id") or "").strip()
            paid_only = {"@cf/moonshotai/kimi-k2.6","@cf/moonshotai/kimi-k2.7-code","@cf/zai-org/glm-5.2","@cf/zai-org/glm-5.3","@cf/zai-org/glm-5.3-flash","@cf/deepseek-ai/deepseek-v4-flash-0731","@cf/deepseek-ai/deepseek-v4.1-flash-1017","@cf/deepseek-ai/deepseek-v4-pro-0813","@cf/thinkingmachines/inkling-2-small"}
            if name and name not in paid_only:
                free = bool(free_tier_enabled)
                rows.append({"model": name, "free_verified": free,
                             "pricing": "provider_free_tier" if free else "usage_based"})
        return rows
    if provider_id == "cohere":
        source = payload.get("models", [])
        for item in source:
            if not isinstance(item, dict):
                continue
            endpoints = item.get("endpoints", [])
            if endpoints and "chat" not in [str(x).lower() for x in endpoints]:
                continue
            name = str(item.get("name", "")).strip()
            if name:
                free = _has_explicit_zero_prices(item) or bool(free_tier_enabled)
                rows.append({"model": name, "free_verified": free,
                             "pricing": "explicit_zero" if _has_explicit_zero_prices(item) else ("provider_free_tier" if free else "trial_key_required")})
        return rows
    from .ai_manager import parse_free_models
    verified_free = set(parse_free_models(payload))
    source = payload.get("data", [])
    if not isinstance(source, list):
        return rows
    for item in source:
        if not isinstance(item, dict):
            continue
        model = str(item.get("id", "")).strip()
        if not model:
            continue
        free = model in verified_free or (provider_id == "groq" and free_tier_enabled)
        lowered = model.lower()
        if any(x in lowered for x in ("whisper","speech","audio","tts","orpheus")):
            continue
        rows.append({"model": model, "free_verified": bool(free),
                     "pricing": "explicit_zero" if model in verified_free else ("provider_free_tier" if free else "unverified")})
    return rows


def discover_provider_catalog(provider_id: str, timeout: int = 20) -> dict:
    """Read one provider's text model catalog and mark only explicit $0/$0 models free."""
    provider_id = str(provider_id or "").strip().lower()
    spec = PROVIDERS.get(provider_id)
    if not spec:
        raise ValueError("Provider haipo kwenye orodha ya MAYG.")
    configured = next((x for x in configured_provider_credentials() if x["id"] == provider_id), None)
    if not configured:
        raise RuntimeError("Weka API key ya provider hii kwanza.")
    base = configured["base_url"].rstrip("/")
    key = configured["api_key"]
    account_id = configured["account_id"]
    headers = {"Accept": "application/json"}
    params = {}
    if provider_id == "gemini":
        url = base + "/models"
        headers["x-goog-api-key"] = key
    elif provider_id == "cloudflare":
        if not account_id:
            raise RuntimeError("Cloudflare Account ID haijawekwa.")
        url = base + "/accounts/" + urllib.parse.quote(account_id, safe="") + "/ai/models/search"
        params = {"task": "Text Generation", "per_page": "100", "hide_experimental": "true"}
        headers["Authorization"] = "Bearer " + key
    elif provider_id == "cohere":
        root = base[:-3] if base.endswith("/v2") else base
        url = root + "/v1/models"
        params = {"endpoint": "chat", "page_size": "100"}
        headers["Authorization"] = "Bearer " + key
    else:
        url = base + "/models"
        headers["Authorization"] = "Bearer " + key
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=max(5, min(int(timeout), 60))) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError("Provider amekataa ombi la modeli (HTTP " + str(exc.code) + ").") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("Orodha ya modeli haipatikani kwa sasa.") from exc
    free_tier_enabled=bool(configured.get("free_tier_enabled"))
    if free_tier_enabled and not spec.get("free_tier_supported"):
        raise RuntimeError("Free-tier mode hairuhusiwi kwa provider huyu.")
    models = _model_rows(provider_id, payload, free_tier_enabled=free_tier_enabled)
    # Some APIs return duplicate aliases or non-text catalog entries.
    unique = {x["model"]: x for x in models}
    result = sorted(unique.values(), key=lambda x: x["model"].lower())
    return {
        "provider": provider_id,
        "label": spec["label"],
        "models": result,
        "available": len(result),
        "free_verified": sum(1 for x in result if x["free_verified"]),
        "blocked_unverified": sum(1 for x in result if not x["free_verified"]),
        "policy": ("MAYG inatumia modeli za free tier kwa idhini ya Admin; hakikisha key/account iko kwenye mpango wa bure usio na billing." if free_tier_enabled else "MAYG itatumia modeli zenye bei ya input na output iliyo wazi kuwa sifuri.")
    }



def validate_provider_credentials(provider_id: str, api_key: str = "", base_url: str = "",
                                  account_id: str = "", free_tier_enabled: bool = False,
                                  timeout: int = 20) -> dict:
    """Validate credentials with the provider's read-only model catalog endpoint.

    Existing saved credentials may be reused when the Admin leaves the key blank.
    Temporary environment overrides are restored even when the provider rejects the key.
    """
    from .providers import env_names, provider_spec

    provider_id = str(provider_id or "").strip().lower()
    spec = provider_spec(provider_id)
    if free_tier_enabled and not spec.get("free_tier_supported"):
        raise ValueError("Free-tier mode hairuhusiwi kwa provider huyu.")

    names = env_names(provider_id)
    configured = next((x for x in configured_provider_credentials()
                       if x["id"] == provider_id), {})
    key = str(api_key or configured.get("api_key") or "").strip()
    base = str(base_url or configured.get("base_url") or spec["base_url"]).strip().rstrip("/")
    account = str(account_id or configured.get("account_id") or "").strip()
    if not key:
        raise RuntimeError("Weka API key ya provider hii kwanza.")
    if len(key) > 1000 or "\n" in key or "\r" in key:
        raise ValueError("API key si sahihi.")
    parsed = urllib.parse.urlparse(base)
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError("API URL lazima iwe HTTPS halali.")
    if spec["account_id_required"] and not account:
        raise ValueError("Cloudflare Account ID inahitajika.")

    staged = {
        names["base_url"]: base,
        names["api_key"]: key,
        names["free_tier"]: "1" if free_tier_enabled else "0",
    }
    if spec["account_id_required"]:
        staged[names["account_id"]] = account
    previous = {name: os.environ.get(name) for name in staged}
    try:
        os.environ.update(staged)
        catalog = discover_provider_catalog(provider_id, timeout=timeout)
    finally:
        for name, value in previous.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value

    return {
        "valid": True,
        "provider": provider_id,
        "label": spec["label"],
        "available": int(catalog.get("available", 0)),
        "free_verified": int(catalog.get("free_verified", 0)),
        "blocked_unverified": int(catalog.get("blocked_unverified", 0)),
    }
