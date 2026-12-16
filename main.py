#!/usr/bin/env python3
import getpass
import os
import secrets
import sys
from pathlib import Path

from mayg.core import Config, MAYGBot, load_dotenv


def _ask_required(prompt, secret=False, default=""):
    while True:
        value = (getpass.getpass(prompt) if secret else input(prompt)).strip()
        if not value and default:
            value = default
        if value:
            return value
        print("Taarifa hii inahitajika; jaribu tena.")


def _valid_https_url(value):
    from urllib.parse import urlparse
    parsed = urlparse(value)
    return parsed.scheme == "https" and bool(parsed.netloc)


def setup_wizard():
    """Collect and validate first-run configuration before writing .env."""
    print("\n=== MAYG: Usanidi wa mara ya kwanza ===")
    print("Majibu yako yatahifadhiwa kwenye .env; API keys na siri hazitaonyeshwa.")
    while True:
        owner = _ask_required("Namba ya mmiliki (+255...): ")
        if __import__("re").fullmatch(r"\+[1-9][0-9]{7,14}", owner):
            break
        print("Tumia muundo wa kimataifa, mfano +2557XXXXXXXX.")
    while True:
        api_url = _ask_required("API Base URL [https://openrouter.ai/api/v1]: ", default="https://openrouter.ai/api/v1")
        if _valid_https_url(api_url):
            break
        print("API URL lazima ianze na https://.")
    api_key = _ask_required("API Key (haitaonekana): ", secret=True)
    backup_url = input("Backup API Base URL (Enter kuruka): ").strip().rstrip("/")
    backup_key = ""
    if backup_url:
        if not _valid_https_url(backup_url):
            raise ValueError("Backup API URL lazima ianze na https://. Anzisha setup tena.")
        backup_key = _ask_required("Backup API Key (haitaonekana): ", secret=True)
    bridge_url = _ask_required("Cloudflare Worker URL [https://mayg-sms-bridge.mwiseco2025.workers.dev]: ", default="https://mayg-sms-bridge.mwiseco2025.workers.dev").rstrip("/")
    if not _valid_https_url(bridge_url):
        raise ValueError("Cloudflare Worker URL lazima ianze na https://. Anzisha setup tena.")
    bridge_device_id = input("Device ID [mayg-android-01]: ").strip() or "mayg-android-01"
    bridge_device_token = secrets.token_urlsafe(32)
    enrollment_secret = _ask_required("MAYG Bridge Enrollment Secret (haitaonekana): ", secret=True)
    values = {
        "MAYG_OWNER_PHONE": owner,
        "MAYG_DB_PATH": "data/mayg.sqlite3",
        "MAYG_POLL_SECONDS": "5",
        "MAYG_SMS_BATCH_SIZE": "100",
        "MAYG_REQUEST_TIMEOUT": "35",
        "AI_PRIMARY_BASE_URL": api_url.rstrip("/"),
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
        print("ONYO: Haikuwezekana kuweka ruhusa 600 kwenye .env.")
    print("\nMipangilio imehifadhiwa kwenye .env.")
    print("Device Token imetengenezwa moja kwa moja; usiishiriki hadharani.")
    load_dotenv()


def main():
    if not Path(".env").exists():
        setup_wizard()
    load_dotenv()
    cfg = Config.from_env()
    if not cfg.owner_phone or not cfg.ai_ready() or not cfg.bridge_ready() or not cfg.bridge_enrollment_secret:
        raise RuntimeError("Usanidi haujakamilika. Hakikisha owner phone, AI API URL/Key, Bridge URL, Device Token na Enrollment Secret vipo kwenye .env.")
    bot = MAYGBot(cfg)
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
