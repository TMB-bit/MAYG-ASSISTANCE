"""MAYG six-provider catalog and private local credential storage."""
from __future__ import annotations
import os
import tempfile
from pathlib import Path
from urllib.parse import urlparse

PROVIDERS = {
 "openrouter":{"label":"OpenRouter","base_url":"https://openrouter.ai/api/v1","api_style":"openai","account_id_required":False,"pricing_metadata":"explicit"},
 "groq":{"label":"Groq","base_url":"https://api.groq.com/openai/v1","api_style":"openai","account_id_required":False,"pricing_metadata":"free_plan_only","free_tier_supported":True},
 "gemini":{"label":"Google Gemini","base_url":"https://generativelanguage.googleapis.com/v1beta","api_style":"gemini","account_id_required":False,"pricing_metadata":"free_tier_project_only","free_tier_supported":True},
 "cloudflare":{"label":"Cloudflare Workers AI","base_url":"https://api.cloudflare.com/client/v4","api_style":"cloudflare_workers_ai","account_id_required":True,"pricing_metadata":"workers_free_plan_only","free_tier_supported":True},
 "sambanova":{"label":"SambaNova","base_url":"https://api.sambanova.ai/v1","api_style":"openai","account_id_required":False,"pricing_metadata":"not_guaranteed"},
 "cohere":{"label":"Cohere","base_url":"https://api.cohere.com/v2","api_style":"cohere","account_id_required":False,"pricing_metadata":"trial_key_testing_only"},
}

def provider_spec(provider_id):
 key=str(provider_id or "").strip().lower()
 if key not in PROVIDERS: raise ValueError("Provider haipo kwenye orodha ya MAYG.")
 return dict(PROVIDERS[key])

def env_names(provider_id):
 provider_spec(provider_id)
 prefix="MAYG_PROVIDER_"+provider_id.upper()+"_"
 return {"base_url":prefix+"BASE_URL","api_key":prefix+"API_KEY","account_id":prefix+"ACCOUNT_ID","free_tier":prefix+"FREE_TIER"}

def mask_secret(value):
 value=str(value or "")
 return (value[:3]+"••••••••"+value[-3:]) if len(value)>8 else ("••••••••" if value else "")

def provider_summary(provider_id, env=None):
 spec=provider_spec(provider_id); env=os.environ if env is None else env; names=env_names(provider_id)
 return {"id":provider_id,"label":spec["label"],"base_url":env.get(names["base_url"],spec["base_url"]),
  "configured":bool(env.get(names["api_key"])),"has_account_id":bool(env.get(names["account_id"])),
  "masked_key":mask_secret(env.get(names["api_key"],"")),"api_style":spec["api_style"],
  "pricing_metadata":spec["pricing_metadata"],
  "free_tier_supported":bool(spec.get("free_tier_supported")),
  "free_tier_enabled":env.get(names["free_tier"],"0")=="1",
  "free_policy":"explicit_zero_or_confirmed_provider_free_tier"}

def list_providers(env=None):
 return [provider_summary(key,env) for key in PROVIDERS]

def save_provider(provider_id, api_key, base_url="", account_id="", env_path=".env", free_tier=False):
 spec=provider_spec(provider_id); names=env_names(provider_id)
 api_key=str(api_key or "").strip(); base_url=str(base_url or spec["base_url"]).strip().rstrip("/")
 account_id=str(account_id or "").strip()
 path=Path(env_path); values={}
 if path.exists():
  for raw in path.read_text(encoding="utf-8").splitlines():
   line=raw.strip()
   if line and not line.startswith("#") and "=" in line:
    k,v=line.split("=",1); values[k.strip()]=v.strip().strip('"').strip("'")
 if not api_key: api_key=str(values.get(names["api_key"]) or os.environ.get(names["api_key"],"")).strip()
 if not api_key or len(api_key)>1000 or "\n" in api_key or "\r" in api_key: raise ValueError("API key haipo au si sahihi.")
 if not account_id and spec["account_id_required"]: account_id=str(values.get(names["account_id"]) or os.environ.get(names["account_id"],"")).strip()
 parsed=urlparse(base_url)
 if parsed.scheme!="https" or not parsed.netloc or parsed.username or parsed.password: raise ValueError("API URL lazima iwe HTTPS halali.")
 if spec["account_id_required"] and not account_id: raise ValueError("Cloudflare Account ID inahitajika.")
 if len(account_id)>200 or "\n" in account_id or "\r" in account_id: raise ValueError("Account ID si sahihi.")
 values[names["base_url"]]=base_url; values[names["api_key"]]=api_key
 if spec["account_id_required"]: values[names["account_id"]]=account_id
 else: values.pop(names["account_id"],None)
 if free_tier and not spec.get("free_tier_supported"):
  raise ValueError("Provider huyu hana free-tier mode iliyothibitishwa na MAYG; tumia modeli zenye bei ya sifuri iliyo wazi.")
 values[names["free_tier"]]="1" if free_tier else "0"
 path.parent.mkdir(parents=True,exist_ok=True)
 fd,temp_name=tempfile.mkstemp(prefix=".mayg-env-",dir=str(path.parent),text=True)
 try:
  with os.fdopen(fd,"w",encoding="utf-8") as stream:
   stream.write("# MAYG configuration; keep this file private.\n")
   stream.write("\n".join(f"{k}={v}" for k,v in values.items())+"\n")
   stream.flush(); os.fsync(stream.fileno())
  os.chmod(temp_name,0o600); os.replace(temp_name,path)
  try: os.chmod(path,0o600)
  except OSError: pass
 finally:
  if os.path.exists(temp_name): os.unlink(temp_name)
 os.environ.update({names["base_url"]:base_url,names["api_key"]:api_key,names["free_tier"]:"1" if free_tier else "0"})
 if spec["account_id_required"]: os.environ[names["account_id"]]=account_id
 return provider_summary(provider_id,{**values,names["api_key"]:api_key})


def configured_provider_credentials(env=None):
    """Return configured provider credentials for local adapter calls only."""
    env=os.environ if env is None else env
    configured=[]
    for provider_id,spec in PROVIDERS.items():
        names=env_names(provider_id)
        base=str(env.get(names["base_url"],spec["base_url"])).strip().rstrip("/")
        key=str(env.get(names["api_key"],"")).strip()
        account=str(env.get(names["account_id"],"")).strip()
        if base and key:
            configured.append({"id":provider_id,"label":spec["label"],"base_url":base,
                "api_key":key,"account_id":account,"api_style":spec["api_style"],
                "free_tier_enabled":env.get(names["free_tier"],"0")=="1"})
    return configured


def configured_openai_providers(env=None):
 """Return configured OpenAI-compatible providers; pricing is verified separately by ai_manager."""
 env=os.environ if env is None else env
 configured=[]
 for provider_id,spec in PROVIDERS.items():
  if spec["api_style"]!="openai":
   continue
  names=env_names(provider_id)
  base=str(env.get(names["base_url"],spec["base_url"])).strip().rstrip("/")
  key=str(env.get(names["api_key"],"")).strip()
  if base and key:
   configured.append({"id":provider_id,"label":spec["label"],"base_url":base,"api_key":key})
 return configured


def delete_provider(provider_id, env_path=".env"):
 """Remove only one provider's credentials/settings; preserve all other .env lines."""
 spec=provider_spec(provider_id)
 names=env_names(provider_id)
 target_keys=set(names.values())
 path=Path(env_path)
 if path.exists():
  kept=[]
  for raw in path.read_text(encoding="utf-8").splitlines():
   stripped=raw.strip()
   key=stripped.split("=",1)[0].strip() if "=" in stripped and not stripped.startswith("#") else ""
   if key not in target_keys:
    kept.append(raw)
  fd,temp_name=tempfile.mkstemp(prefix=".mayg-env-",dir=str(path.parent),text=True)
  try:
   with os.fdopen(fd,"w",encoding="utf-8") as stream:
    stream.write("\n".join(kept).rstrip()+"\n" if kept else "")
    stream.flush(); os.fsync(stream.fileno())
   os.chmod(temp_name,0o600); os.replace(temp_name,path)
   try: os.chmod(path,0o600)
   except OSError: pass
  finally:
   if os.path.exists(temp_name): os.unlink(temp_name)
 for env_key in target_keys:
  os.environ.pop(env_key,None)
 return {"id":provider_id,"label":spec["label"],"deleted":True,"configured":False}
