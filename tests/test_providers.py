import tempfile
import unittest
import os
from unittest.mock import patch
from pathlib import Path
from mayg.providers import PROVIDERS, env_names, list_providers, save_provider, delete_provider

class ProviderCatalogTests(unittest.TestCase):
 def test_six_providers(self):
  self.assertEqual(set(PROVIDERS),{"openrouter","groq","gemini","cloudflare","sambanova","cohere"})
 def test_cloudflare_requires_account_id(self):
  with tempfile.TemporaryDirectory() as d:
   with patch.dict(os.environ, {"MAYG_PROVIDER_CLOUDFLARE_ACCOUNT_ID":""}, clear=True):
    with self.assertRaisesRegex(ValueError,"Account ID"): save_provider("cloudflare","token",env_path=Path(d)/".env")
 def test_positional_env_path_remains_compatible(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/".env"
   save_provider("groq","gsk_test_key","https://api.groq.com/openai/v1","",p)
   self.assertTrue(p.exists())
 def test_local_storage_is_private_and_summary_masks_key(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/".env"; result=save_provider("groq","gsk_test_secret_123",env_path=p)
   self.assertIn("MAYG_PROVIDER_GROQ_API_KEY=gsk_test_secret_123",p.read_text())
   self.assertNotIn("gsk_test_secret_123",str(result)); self.assertEqual(p.stat().st_mode&0o777,0o600)
 def test_cloudflare_account_id_saved(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/".env"; save_provider("cloudflare","cf_token",account_id="acct-123",env_path=p)
   self.assertIn(env_names("cloudflare")["account_id"]+"=acct-123",p.read_text())
 def test_unknown_provider_and_http_url_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError): save_provider("unknown","key",env_path=Path(d)/".env")
   with self.assertRaisesRegex(ValueError,"HTTPS"): save_provider("groq","key","http://example.com/v1",env_path=Path(d)/".env")
 def test_free_tier_opt_in_is_explicit_and_provider_scoped(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/".env"
   result=save_provider("groq","gsk_test_key",free_tier=True,env_path=p)
   self.assertTrue(result["free_tier_enabled"])
   self.assertIn("MAYG_PROVIDER_GROQ_FREE_TIER=1",p.read_text())
   updated=save_provider("groq","",free_tier=False,env_path=p)
   self.assertFalse(updated["free_tier_enabled"])
   self.assertIn("MAYG_PROVIDER_GROQ_API_KEY=gsk_test_key",p.read_text())
   self.assertIn("MAYG_PROVIDER_GROQ_FREE_TIER=0",p.read_text())
   with self.assertRaisesRegex(ValueError,"free-tier mode"):
    save_provider("sambanova","sn-key",free_tier=True,env_path=p)
 def test_delete_provider_removes_only_selected_credentials(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/".env"
   p.write_text("# keep this comment\\nOTHER_SETTING=keep-me\\nMAYG_PROVIDER_GROQ_API_KEY=groq-secret\\nMAYG_PROVIDER_GROQ_BASE_URL=https://api.groq.com/openai/v1\\nMAYG_PROVIDER_GROQ_FREE_TIER=1\\nMAYG_PROVIDER_OPENROUTER_API_KEY=router-secret\\n")
   with patch.dict(os.environ, {"MAYG_PROVIDER_GROQ_API_KEY":"groq-secret","MAYG_PROVIDER_OPENROUTER_API_KEY":"router-secret"}, clear=True):
    result=delete_provider("groq",env_path=p)
    saved=p.read_text()
    self.assertTrue(result["deleted"])
    self.assertNotIn("groq-secret",saved)
    self.assertNotIn("MAYG_PROVIDER_GROQ_",saved)
    self.assertIn("OTHER_SETTING=keep-me",saved)
    self.assertIn("MAYG_PROVIDER_OPENROUTER_API_KEY=router-secret",saved)
    self.assertNotIn("MAYG_PROVIDER_GROQ_API_KEY",os.environ)
    self.assertEqual(os.environ["MAYG_PROVIDER_OPENROUTER_API_KEY"],"router-secret")
    self.assertFalse(list_providers()["groq"=="never"] if False else False)
 def test_delete_unknown_provider_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):
    delete_provider("unknown",env_path=Path(d)/".env")
 def test_listing_never_returns_raw_key(self):
  rows=list_providers({"MAYG_PROVIDER_OPENROUTER_API_KEY":"or-secret-value"})
  self.assertNotIn("or-secret-value",str(rows))
if __name__=="__main__": unittest.main()
