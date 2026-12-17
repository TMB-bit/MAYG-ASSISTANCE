import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from mayg.core import AIEngine, Store
from mayg.providers import configured_openai_providers


class ConfiguredProviderDiscoveryTests(unittest.TestCase):
    def test_only_configured_openai_compatible_providers_are_returned(self):
        env = {
            "MAYG_PROVIDER_OPENROUTER_API_KEY": "or-secret",
            "MAYG_PROVIDER_GROQ_API_KEY": "groq-secret",
            "MAYG_PROVIDER_GEMINI_API_KEY": "gemini-secret",
            "MAYG_PROVIDER_CLOUDFLARE_API_KEY": "cf-secret",
            "MAYG_PROVIDER_CLOUDFLARE_ACCOUNT_ID": "account-123",
            "MAYG_PROVIDER_SAMBANOVA_API_KEY": "",
            "MAYG_PROVIDER_COHERE_API_KEY": "cohere-secret",
        }
        configured = configured_openai_providers(env)
        ids = {item["id"] for item in configured}
        self.assertEqual(ids, {"openrouter", "groq"})
        self.assertNotIn("gemini", ids)
        self.assertNotIn("cloudflare", ids)
        self.assertNotIn("cohere", ids)

    def test_discovery_can_be_scoped_to_one_provider(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            cfg = SimpleNamespace(
                ai_primary_url="", ai_primary_key="", ai_backup_url="", ai_backup_key="",
                request_timeout=10,
            )
            engine = AIEngine(cfg, store)
            providers = [
                {"id": "openrouter", "label": "OpenRouter",
                 "base_url": "https://openrouter.ai/api/v1", "api_key": "or-secret", "api_style": "openai"},
                {"id": "groq", "label": "Groq",
                 "base_url": "https://api.groq.com/openai/v1", "api_key": "groq-secret", "api_style": "openai"},
            ]
            def discover(base, key, timeout):
                return ["verified/free-model"]
            with patch("mayg.providers.configured_provider_credentials", return_value=providers), \
                 patch("mayg.ai_manager.discover_free_models", side_effect=discover):
                candidates = engine.discover_models(force=True, provider_id="groq")
            self.assertEqual(len(candidates), 1)
            self.assertEqual(candidates[0]["provider"], "Groq")
            self.assertEqual(candidates[0]["base"], "https://api.groq.com/openai/v1")
            store.close()

    def test_forced_provider_scoped_discovery_excludes_primary_and_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            cfg = SimpleNamespace(
                ai_primary_url="https://primary.example/v1", ai_primary_key="primary-secret",
                ai_backup_url="https://backup.example/v1", ai_backup_key="backup-secret",
                request_timeout=10,
            )
            engine = AIEngine(cfg, store)
            providers = [
                {"id": "groq", "label": "Groq",
                 "base_url": "https://api.groq.com/openai/v1", "api_key": "groq-secret", "api_style": "openai"},
            ]
            queried = []
            def discover(base, key, timeout):
                queried.append((base, key))
                return ["groq/free"] if "groq.com" in base else ["not-allowed/free"]
            with patch("mayg.providers.configured_provider_credentials", return_value=providers), \
                 patch("mayg.ai_manager.discover_free_models", side_effect=discover):
                candidates = engine.discover_models(force=True, provider_id="groq")
            self.assertEqual(queried, [("https://api.groq.com/openai/v1", "groq-secret")])
            self.assertEqual([item["model"] for item in candidates], ["groq/free"])
            store.close()

    def test_provider_scoped_discovery_filters_global_cache(self):
        import json
        import time
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            cfg = SimpleNamespace(
                ai_primary_url="", ai_primary_key="", ai_backup_url="", ai_backup_key="",
                request_timeout=10,
            )
            engine = AIEngine(cfg, store)
            providers = [
                {"id": "openrouter", "label": "OpenRouter",
                 "base_url": "https://openrouter.ai/api/v1", "api_key": "or-secret", "api_style": "openai"},
                {"id": "groq", "label": "Groq",
                 "base_url": "https://api.groq.com/openai/v1", "api_key": "groq-secret", "api_style": "openai"},
            ]
            store.set("free_model_candidates_v3:groq", json.dumps({
                "checked_at": time.time(),
                "models": [
                    {"base": "https://openrouter.ai/api/v1", "model": "or/free", "provider": "OpenRouter"},
                    {"base": "https://api.groq.com/openai/v1", "model": "groq/free", "provider": "Groq"},
                ],
            }))
            with patch("mayg.providers.configured_provider_credentials", return_value=providers):
                candidates = engine.discover_models(provider_id="groq")
            self.assertEqual([item["model"] for item in candidates], ["groq/free"])
            store.close()

    def test_ai_engine_queries_configured_compatible_providers(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            cfg = SimpleNamespace(
                ai_primary_url="", ai_primary_key="", ai_backup_url="", ai_backup_key="",
                request_timeout=10,
            )
            engine = AIEngine(cfg, store)
            providers = [
                {"id": "openrouter", "label": "OpenRouter",
                 "base_url": "https://openrouter.ai/api/v1", "api_key": "or-secret", "api_style": "openai"},
                {"id": "groq", "label": "Groq",
                 "base_url": "https://api.groq.com/openai/v1", "api_key": "groq-secret", "api_style": "openai"},
            ]
            def discover(base, key, timeout):
                self.assertIn(key, {"or-secret", "groq-secret"})
                return ["verified/free-model"]
            with patch("mayg.providers.configured_provider_credentials", return_value=providers), \
                 patch("mayg.ai_manager.discover_free_models", side_effect=discover):
                candidates = engine.discover_models(force=True)
            self.assertEqual({item["provider"] for item in candidates}, {"OpenRouter", "Groq"})
            self.assertEqual(len(candidates), 2)
            self.assertTrue(all(item["model"] == "verified/free-model" for item in candidates))
            store.close()


if __name__ == "__main__":
    unittest.main()
