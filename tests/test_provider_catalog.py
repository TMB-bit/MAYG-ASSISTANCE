import unittest
from unittest.mock import patch

from mayg.provider_catalog import _model_rows, discover_provider_catalog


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

    def test_catalog_requires_configured_credentials(self):
        with patch("mayg.provider_catalog.configured_provider_credentials", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "API key"):
                discover_provider_catalog("gemini")


if __name__ == "__main__":
    unittest.main()
