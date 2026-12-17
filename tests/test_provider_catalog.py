import unittest
from unittest.mock import patch

from mayg.provider_catalog import _model_rows, discover_provider_catalog, validate_provider_credentials


class ProviderCatalogTests(unittest.TestCase):
    def test_gemini_lists_only_generate_content_models_and_marks_price_unknown(self):
        payload = {"models": [
            {"name": "models/gemini-flash", "supportedGenerationMethods": ["generateContent"]},
            {"name": "models/embed", "supportedGenerationMethods": ["embedContent"]},
        ]}
        rows = _model_rows("gemini", payload)
        self.assertEqual([x["model"] for x in rows], ["gemini-flash"])
        self.assertFalse(rows[0]["free_verified"])
        self.assertEqual(rows[0]["pricing"], "unverified")

    def test_cloudflare_filters_to_text_generation_and_never_assumes_free(self):
        payload = {"result": [
            {"name": "@cf/meta/llama", "task": "Text Generation"},
            {"name": "@cf/openai/whisper", "task": "Automatic Speech Recognition"},
        ]}
        rows = _model_rows("cloudflare", payload)
        self.assertEqual([x["model"] for x in rows], ["@cf/meta/llama"])
        self.assertEqual(rows[0]["pricing"], "usage_based")

    def test_cohere_lists_chat_models_but_trial_or_prod_price_is_not_assumed(self):
        payload = {"models": [
            {"name": "command-a", "endpoints": ["chat"]},
            {"name": "embed-v4", "endpoints": ["embed"]},
        ]}
        rows = _model_rows("cohere", payload)
        self.assertEqual([x["model"] for x in rows], ["command-a"])
        self.assertEqual(rows[0]["pricing"], "trial_key_required")
        self.assertFalse(rows[0]["free_verified"])

    def test_openai_catalog_requires_explicit_zero_input_and_output_prices(self):
        payload = {"data": [
            {"id": "free/text", "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "unknown/text", "pricing": {"prompt": "0"}},
            {"id": "paid/text", "pricing": {"prompt": "0.1", "completion": "0"}},
        ]}
        rows = _model_rows("openrouter", payload)
        self.assertEqual([x["model"] for x in rows if x["free_verified"]], ["free/text"])

    def test_openrouter_toolcall_only_free_models_are_not_verified_for_chat(self):
        payload = {"data": [
            {"id": "scaledown/toolcall-fast:free",
             "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "provider/ordinary-chat:free",
             "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]}},
        ]}
        rows = _model_rows("openrouter", payload)
        verified = [x["model"] for x in rows if x["free_verified"]]
        self.assertEqual(verified, ["provider/ordinary-chat:free"])

    def test_catalog_requires_configured_credentials(self):
        with patch("mayg.provider_catalog.configured_provider_credentials", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "API key"):
                discover_provider_catalog("gemini")


    def test_validation_uses_temporary_credentials_and_restores_saved_key(self):
        import os
        from mayg.providers import env_names
        names = env_names("groq")
        observed = {}

        def fake_discovery(provider_id, timeout):
            observed["key"] = os.environ.get(names["api_key"])
            observed["base"] = os.environ.get(names["base_url"])
            return {"available": 4, "free_verified": 2, "blocked_unverified": 2}

        with (
            patch.dict(os.environ, {names["api_key"]: "existing-key"}, clear=False),
            patch("mayg.provider_catalog.discover_provider_catalog", side_effect=fake_discovery),
        ):
            result = validate_provider_credentials(
                "groq", api_key="temporary-key",
                base_url="https://api.groq.com/openai/v1", timeout=7
            )
            self.assertEqual(os.environ.get(names["api_key"]), "existing-key")

        self.assertEqual(observed["key"], "temporary-key")
        self.assertEqual(observed["base"], "https://api.groq.com/openai/v1")
        self.assertEqual(result["available"], 4)
        self.assertEqual(result["free_verified"], 2)
        self.assertTrue(result["valid"])

    def test_validation_restores_environment_when_provider_rejects_key(self):
        import os
        from mayg.providers import env_names
        names = env_names("openrouter")
        with (
            patch.dict(os.environ, {names["api_key"]: "existing-key"}, clear=False),
            patch("mayg.provider_catalog.discover_provider_catalog",
                  side_effect=RuntimeError("Provider amekataa ombi (HTTP 401).")),
        ):
            with self.assertRaisesRegex(RuntimeError, "HTTP 401"):
                validate_provider_credentials(
                    "openrouter", api_key="bad-key",
                    base_url="https://openrouter.ai/api/v1"
                )
            self.assertEqual(os.environ.get(names["api_key"]), "existing-key")

    def test_validation_rejects_unsupported_free_tier_before_network(self):
        with patch("mayg.provider_catalog.discover_provider_catalog") as discover:
            with self.assertRaisesRegex(ValueError, "(?i)free-tier mode"):
                validate_provider_credentials(
                    "sambanova", api_key="key",
                    base_url="https://api.sambanova.ai/v1",
                    free_tier_enabled=True
                )
            discover.assert_not_called()


if __name__ == "__main__":
    unittest.main()
