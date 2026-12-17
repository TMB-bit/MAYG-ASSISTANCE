import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mayg.core import AIEngine, Store
from mayg.provider_catalog import _model_rows


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


class NativeProviderAdapterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(self.temp.name + "/mayg.sqlite3")
        self.cfg = SimpleNamespace(
            ai_primary_url="https://legacy.example/v1",
            ai_primary_key="legacy-secret",
            ai_backup_url="",
            ai_backup_key="",
            request_timeout=10,
        )
        self.engine = AIEngine(self.cfg, self.store)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def _profile(self, provider_id, base, style, account_id=""):
        return {
            "id": provider_id,
            "label": provider_id,
            "base_url": base,
            "api_key": "provider-secret",
            "account_id": account_id,
            "api_style": style,
        }

    def test_gemini_generate_content_adapter(self):
        profile = self._profile(
            "gemini", "https://generativelanguage.googleapis.com/v1beta", "gemini"
        )
        seen = []

        def fake_urlopen(request, timeout=None):
            seen.append(request)
            return FakeResponse({
                "candidates": [{"content": {"parts": [{"text": "Habari"}]}}]
            })

        messages = [
            {"role": "system", "content": "Jibu kwa Kiswahili."},
            {"role": "user", "content": "Habari"},
            {"role": "assistant", "content": "Poa"},
            {"role": "user", "content": "Unaendeleaje?"},
        ]
        with patch("mayg.providers.configured_provider_credentials", return_value=[profile]), \
             patch("mayg.core.urllib.request.urlopen", side_effect=fake_urlopen):
            answer = self.engine._chat(profile["base_url"], "provider-secret", "gemini-flash", messages)

        self.assertEqual(answer, "Habari")
        request = seen[0]
        self.assertTrue(request.full_url.endswith("/models/gemini-flash:generateContent"))
        self.assertEqual(request.get_header("X-goog-api-key"), "provider-secret")
        body = json.loads(request.data)
        self.assertEqual(body["systemInstruction"]["parts"][0]["text"], "Jibu kwa Kiswahili.")
        self.assertEqual(body["contents"][1]["role"], "model")

    def test_cloudflare_workers_ai_chat_adapter(self):
        profile = self._profile(
            "cloudflare", "https://api.cloudflare.com/client/v4",
            "cloudflare_workers_ai", "acct-123"
        )
        seen = []

        def fake_urlopen(request, timeout=None):
            seen.append(request)
            return FakeResponse({"success": True, "result": {"response": "Nipo salama"}})

        with patch("mayg.providers.configured_provider_credentials", return_value=[profile]), \
             patch("mayg.core.urllib.request.urlopen", side_effect=fake_urlopen):
            answer = self.engine._chat(
                profile["base_url"], "provider-secret", "@cf/meta/llama-3.1-8b-instruct",
                [{"role": "user", "content": "Habari"}]
            )

        self.assertEqual(answer, "Nipo salama")
        request = seen[0]
        self.assertIn("/accounts/acct-123/ai/run/@cf/meta/llama-3.1-8b-instruct", request.full_url)
        self.assertEqual(request.get_header("Authorization"), "Bearer provider-secret")
        self.assertEqual(json.loads(request.data)["messages"][0]["content"], "Habari")

    def test_cohere_v2_chat_adapter(self):
        profile = self._profile("cohere", "https://api.cohere.com/v2", "cohere")
        seen = []

        def fake_urlopen(request, timeout=None):
            seen.append(request)
            return FakeResponse({
                "message": {"content": [{"type": "text", "text": "Poa kabisa"}]}
            })

        with patch("mayg.providers.configured_provider_credentials", return_value=[profile]), \
             patch("mayg.core.urllib.request.urlopen", side_effect=fake_urlopen):
            answer = self.engine._chat(
                profile["base_url"], "provider-secret", "command-a",
                [{"role": "user", "content": "Habari"}]
            )

        self.assertEqual(answer, "Poa kabisa")
        request = seen[0]
        self.assertTrue(request.full_url.endswith("/v2/chat"))
        self.assertEqual(request.get_header("Authorization"), "Bearer provider-secret")
        self.assertEqual(json.loads(request.data)["model"], "command-a")

    def test_native_gemini_catalog_requires_explicit_zero_input_and_output_price(self):
        payload = {"models": [
            {"name": "models/free-flash", "supportedGenerationMethods": ["generateContent"],
             "pricing": {"prompt": "0", "completion": "0"}},
            {"name": "models/unknown-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embed", "supportedGenerationMethods": ["embedContent"],
             "pricing": {"prompt": "0", "completion": "0"}},
        ]}
        rows = _model_rows("gemini", payload)
        free = [item["model"] for item in rows if item["free_verified"]]
        self.assertEqual(free, ["free-flash"])
        self.assertEqual(len(rows), 2)

    def test_groq_free_tier_catalog_is_opt_in(self):
        payload = {"data": [{"id": "llama-3.3-70b-versatile"}, {"id": "whisper-large-v3"}]}
        from mayg.provider_catalog import _model_rows
        self.assertEqual([x["model"] for x in _model_rows("groq", payload) if x["free_verified"]], [])
        rows = _model_rows("groq", payload, free_tier_enabled=True)
        self.assertEqual([x["model"] for x in rows if x["free_verified"]], ["llama-3.3-70b-versatile"])

    def test_groq_free_tier_discovery_uses_provider_catalog_only_after_opt_in(self):
        profile = self._profile("groq", "https://api.groq.com/openai/v1", "openai")
        profile["free_tier_enabled"] = True
        catalog = {"models": [{"model": "llama-3.3-70b-versatile", "free_verified": True}]}
        with patch("mayg.providers.configured_provider_credentials", return_value=[profile]), \
             patch("mayg.provider_catalog.discover_provider_catalog", return_value=catalog), \
             patch("mayg.ai_manager.discover_free_models") as strict_discovery:
            candidates = self.engine.discover_models(force=True, provider_id="groq")
        self.assertEqual([x["model"] for x in candidates], ["llama-3.3-70b-versatile"])
        strict_discovery.assert_not_called()

    def test_native_provider_discovery_only_admits_verified_free_candidates(self):
        profile = self._profile(
            "gemini", "https://generativelanguage.googleapis.com/v1beta", "gemini"
        )
        catalog = {
            "models": [
                {"model": "free-flash", "free_verified": True},
                {"model": "unknown-flash", "free_verified": False},
            ]
        }
        with patch("mayg.providers.configured_provider_credentials", return_value=[profile]), \
             patch("mayg.provider_catalog.discover_provider_catalog", return_value=catalog), \
             patch("mayg.ai_manager.discover_free_models") as openai_discovery:
            candidates = self.engine.discover_models(force=True, provider_id="gemini")

        self.assertEqual([item["model"] for item in candidates], ["free-flash"])
        self.assertEqual(candidates[0]["provider"], "gemini")
        openai_discovery.assert_not_called()


if __name__ == "__main__":
    unittest.main()
