#!/usr/bin/env python3
import getpass
import os
import secrets
import sys
from pathlib import Path

from mayg.core import Config, MAYGBot, load_dotenv


def setup_wizard():
    """First-run interactive setup; secrets are never echoed to the terminal."""
    print("\n=== MAYG: Usanidi wa mara ya kwanza ===")
    print("Weka taarifa za API. MAYG itachagua modeli zilizothibitishwa kuwa bure.")
    owner = input("Namba ya mmiliki (+255...): ").strip()
    api_url = input("API Base URL [https://openrouter.ai/api/v1]: ").strip()
    api_url = api_url or "https://openrouter.ai/api/v1"
    api_key = getpass.getpass("API Key (haitaonekana): ").strip()
    backup_url = input("Backup API Base URL (Enter kuruka): ").strip()
    backup_key = getpass.getpass("Backup API Key (Enter kuruka): ").strip() if backup_url else ""
    bridge_url = input("Cloudflare Worker URL (Enter kuweka baadaye): ").strip().rstrip("/")
    bridge_device_id = input("Device ID [mayg-android-01]: ").strip() or "mayg-android-01"
    bridge_device_token = secrets.token_urlsafe(32)
    enrollment_secret = getpass.getpass("MAYG Bridge Enrollment Secret (Enter kuweka baadaye): ").strip()
    values = {
        "MAYG_OWNER_PHONE": owner,
        "MAYG_DB_PATH": "data/mayg.sqlite3",
        "MAYG_POLL_SECONDS": "5",
        "MAYG_SMS_BATCH_SIZE": "100",
        "MAYG_REQUEST_TIMEOUT": "35",
        "AI_PRIMARY_BASE_URL": api_url,
        "AI_PRIMARY_API_KEY": api_key,
        "AI_PRIMARY_MODEL": "",
        "AI_BACKUP_BASE_URL": backup_url,
        "AI_BACKUP_API_KEY": backup_key,
        "AI_BACKUP_MODEL": "",
        "MAYG_BRIDGE_URL": bridge_url,
        "MAYG_DEVICE_ID": bridge_device_id,
        "MAYG_DEVICE_TOKEN": bridge_device_token,
        "MAYG_BRIDGE_ENROLLMENT_SECRET": enrollment_secret,
    }
    lines = ["# MAYG configuration; keep this file private."]
    lines.extend(f"{key}={value}" for key, value in values.items())
    path = Path(".env")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    print("\nMipangilio imehifadhiwa kwenye .env (ruhusa 600 inapoungwa mkono).")
    print("Device Token imetengenezwa moja kwa moja; usiishiriki hadharani.")
    if not api_key:
        print("ONYO: API Key haijawekwa; AI haitakuwa tayari.")
    if not owner:
        print("ONYO: Namba ya mmiliki haijawekwa; jaza .env kabla ya kuanza.")
    if not bridge_url or not enrollment_secret:
        print("ONYO: Bridge haijakamilika; unaweza kuiweka kwenye .env kabla ya kuwasha.")
    load_dotenv()


def main():
    if not Path(".env").exists():
        setup_wizard()
    load_dotenv()
    bot = MAYGBot(Config.from_env())
    try:
        bot.run()
    except KeyboardInterrupt:
        print("MAYG imesimamishwa.")
    except Exception as exc:
        print(f"Imeshindwa kuanzisha MAYG: {exc}", file=sys.stderr)
        return 1
    finally:
        bot.store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
