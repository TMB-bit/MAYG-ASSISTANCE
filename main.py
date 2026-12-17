#!/usr/bin/env python3
import getpass
import os
import secrets
import sys
from pathlib import Path

from mayg.core import Config, MAYGBot, Store, load_dotenv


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


def _read_env_values():
    values = {}
    path = Path(".env")
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def _write_env_values(values):
    lines = ["# MAYG configuration; keep this file private."]
    lines.extend(f"{key}={value}" for key, value in values.items())
    path = Path(".env")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        print("ONYO: Haikuwezekana kuweka ruhusa 600 kwenye .env.")


def configure_env():
    load_dotenv()
    values = _read_env_values()
    fields = {
        "1": ("AI_PRIMARY_BASE_URL", "Primary API URL", False),
        "2": ("AI_PRIMARY_API_KEY", "Primary API Key", True),
        "3": ("AI_BACKUP_BASE_URL", "Backup API URL (inaweza kuwa tupu)", False),
        "4": ("AI_BACKUP_API_KEY", "Backup API Key (inaweza kuwa tupu)", True),
        "5": ("MAYG_BRIDGE_URL", "Cloudflare Bridge URL", False),
        "6": ("MAYG_DEVICE_ID", "Device ID", False),
        "7": ("MAYG_REQUEST_TIMEOUT", "Request timeout (5-90)", False),
        "8": ("MAYG_POLL_SECONDS", "Poll interval (3-60)", False),
    }
    print("\\n=== MAYG ENV salama ===")
    for key, (env_key, label, secret) in fields.items():
        print(f"{key}. {label}")
    print("9. Badili mmiliki (uthibitisho mpya)")
    choice = input("Chagua namba ya sehemu ya kubadili: ").strip()
    if choice == "9":
        return change_owner()
    if choice not in fields:
        print("Chaguo si sahihi; hakuna mabadiliko.")
        return 1
    env_key, label, secret = fields[choice]
    value = (getpass.getpass(f"{label}: ") if secret else input(f"{label}: ")).strip()
    if env_key in {"AI_PRIMARY_BASE_URL", "AI_BACKUP_BASE_URL", "MAYG_BRIDGE_URL"}:
        if value and not _valid_https_url(value):
            print("URL lazima ianze na https://.")
            return 1
    if env_key == "MAYG_OWNER_PHONE" and not __import__("re").fullmatch(r"\+[1-9][0-9]{7,14}", value):
        print("Tumia namba ya kimataifa, mfano +2557XXXXXXXX.")
        return 1
    if env_key == "MAYG_REQUEST_TIMEOUT":
        if not value.isdigit() or not 5 <= int(value) <= 90:
            print("Timeout lazima iwe 5 hadi 90.")
            return 1
    if env_key == "MAYG_POLL_SECONDS":
        if not value.isdigit() or not 3 <= int(value) <= 60:
            print("Poll interval lazima iwe 3 hadi 60.")
            return 1
    if not value and env_key not in {"AI_BACKUP_BASE_URL", "AI_BACKUP_API_KEY"}:
        print("Thamani hii haiwezi kuwa tupu.")
        return 1
    values[env_key] = value.rstrip("/") if env_key.endswith("_URL") else value
    _write_env_values(values)
    print("ENV imehifadhiwa. Anzisha upya MAYG ili mabadiliko yaanze.")
    return 0


def change_owner():
    load_dotenv()
    cfg = Config.from_env()
    store = Store(cfg.db_path)
    try:
        if store.get("owner_verified") != "1":
            raise RuntimeError("Mmiliki wa sasa lazima awe amethibitishwa.")
        print("Kubadili mmiliki kutasitisha uthibitisho wa zamani.")
        while True:
            number = input("Namba mpya ya mmiliki (+255...): ").strip()
            if __import__("re").fullmatch(r"\\+[1-9][0-9]{7,14}", number) and number != store.get("owner_assistant_phone"):
                break
            print("Namba si sahihi au ni namba ya msaidizi.")
        confirm = input(f"Thibitisha mmiliki mpya {number}? (NDIYO/HAPANA): ").strip().upper()
        if confirm != "NDIYO":
            print("Hakuna mabadiliko.")
            return 1
        code = f"{secrets.randbelow(900000)+100000}"
        store.set("owner_phone", number)
        store.set("owner_verified", "0")
        store.set("owner_challenge", code)
        values = _read_env_values()
        values["MAYG_OWNER_PHONE"] = number
        _write_env_values(values)
        print("Mmiliki mpya amewekwa lakini bado hajathibitishwa.")
        print(f"Kutoka namba mpya, tuma SMS kwenda SIM ya MAYG: .thibitisha {code}")
        return 0
    finally:
        store.close()


def setup_wizard():
    """Collect and validate first-run configuration before writing .env."""
    print("\n=== MAYG: Usanidi wa mara ya kwanza ===")
    print("Majibu yako yatahifadhiwa kwenye .env; API keys na siri hazitaonyeshwa.")
    while True:
        owner = _ask_required("Namba ya mmiliki (+255...): ")
        if __import__("re").fullmatch(r"\+[1-9][0-9]{7,14}", owner):
            break
        print("Tumia muundo wa kimataifa, mfano +2557XXXXXXXX.")
    print("Unaweza kusanidi provider sita baadaye kupitia Dashboard > AI > Provider Manager.")
    api_url = input("Legacy OpenAI-compatible API Base URL (optional; Enter kuruka): ").strip().rstrip("/")
    api_key = ""
    if api_url:
        if not _valid_https_url(api_url):
            raise ValueError("API URL lazima ianze na https://. Anzisha setup tena.")
        api_key = _ask_required("Legacy API Key (haitaonekana): ", secret=True)
    backup_url = input("Legacy Backup API Base URL (optional; Enter kuruka): ").strip().rstrip("/")
    backup_key = ""
    if backup_url:
        if not _valid_https_url(backup_url):
            raise ValueError("Backup API URL lazima ianze na https://. Anzisha setup tena.")
        backup_key = _ask_required("Legacy Backup API Key (haitaonekana): ", secret=True)
    bridge_url = _ask_required("Cloudflare Worker URL [https://mayg-sms-bridge.mwiseco2025.workers.dev]: ", default="https://mayg-sms-bridge.mwiseco2025.workers.dev").rstrip("/")
    if not _valid_https_url(bridge_url):
        raise ValueError("Cloudflare Worker URL lazima ianze na https://. Anzisha setup tena.")
    bridge_device_id = input("Device ID [mayg-android-01]: ").strip() or "mayg-android-01"
    bridge_device_token = secrets.token_urlsafe(32)
    enrollment_secret = _ask_required("MAYG Bridge Enrollment Secret (haitaonekana): ", secret=True)
    # Preserve any existing provider credentials when the wizard is run again.
    values = _read_env_values()
    values.update({
        "MAYG_OWNER_PHONE": owner,
        "MAYG_DB_PATH": values.get("MAYG_DB_PATH", "data/mayg.sqlite3"),
        "MAYG_POLL_SECONDS": values.get("MAYG_POLL_SECONDS", "5"),
        "MAYG_SMS_BATCH_SIZE": values.get("MAYG_SMS_BATCH_SIZE", "100"),
        "MAYG_REQUEST_TIMEOUT": values.get("MAYG_REQUEST_TIMEOUT", "35"),
        "MAYG_BRIDGE_URL": bridge_url,
        "MAYG_DEVICE_ID": bridge_device_id,
        "MAYG_DEVICE_TOKEN": bridge_device_token,
        "MAYG_BRIDGE_ENROLLMENT_SECRET": enrollment_secret,
    })
    if api_url:
        values.update({
            "AI_PRIMARY_BASE_URL": api_url,
            "AI_PRIMARY_API_KEY": api_key,
            "AI_PRIMARY_MODEL": "",
        })
    if backup_url:
        values.update({
            "AI_BACKUP_BASE_URL": backup_url,
            "AI_BACKUP_API_KEY": backup_key,
            "AI_BACKUP_MODEL": "",
        })
    _write_env_values(values)
    print("\nMipangilio imehifadhiwa kwenye .env.")
    print("Device Token imetengenezwa moja kwa moja; usiishiriki hadharani.")
    load_dotenv()


def configure_assistant():
    """Set the trusted owner assistant locally; the number is stored in SQLite, never in .env."""
    load_dotenv()
    cfg = Config.from_env()
    store = Store(cfg.db_path)
    try:
        if store.get("owner_verified") != "1":
            raise RuntimeError("Mmiliki mkuu lazima awe amethibitishwa kabla ya kuongeza msaidizi.")
        print("Usanidi wa Msaidizi wa Mmiliki (hufanyika ndani ya Termux).")
        current = store.get("owner_assistant_phone")
        if current:
            print(f"Msaidizi wa sasa: {current}")
        while True:
            number = input("Namba ya msaidizi (+255...): ").strip()
            import re
            from mayg.core import normalize_number
            number = normalize_number(number)
            if re.fullmatch(r"\+[1-9][0-9]{7,14}", number) and number != store.get("owner_phone"):
                break
            print("Namba si sahihi au inafanana na namba ya mmiliki; jaribu tena.")
        confirm = input(f"Thibitisha kuweka {number} kama Msaidizi wa Mmiliki? (NDIYO/HAPANA): ").strip().upper()
        if confirm != "NDIYO":
            print("Hakuna mabadiliko yaliyofanyika.")
            return 1
        store.set("owner_assistant_phone", number)
        print("Msaidizi amehifadhiwa kwenye SQLite. ENV haijabadilishwa.")
        return 0
    finally:
        store.close()


def remove_assistant():
    load_dotenv()
    cfg = Config.from_env()
    store = Store(cfg.db_path)
    try:
        if store.get("owner_verified") != "1":
            raise RuntimeError("Mmiliki mkuu lazima awe amethibitishwa.")
        current = store.get("owner_assistant_phone")
        if not current:
            print("Hakuna msaidizi aliyesajiliwa.")
            return 0
        confirm = input(f"Ondoa ruhusa za msaidizi {current}? (NDIYO/HAPANA): ").strip().upper()
        if confirm != "NDIYO":
            print("Hakuna mabadiliko yaliyofanyika.")
            return 1
        store.set("owner_assistant_phone", "")
        print("Ruhusa za msaidizi zimeondolewa.")
        return 0
    finally:
        store.close()


def main():
    if "--configure-env" in sys.argv:
        return configure_env()
    if "--change-owner" in sys.argv:
        return change_owner()
    if "--configure-assistant" in sys.argv:
        return configure_assistant()
    if "--remove-assistant" in sys.argv:
        return remove_assistant()
    if not Path(".env").exists():
        setup_wizard()
    load_dotenv()
    cfg = Config.from_env()
    if not cfg.owner_phone or not cfg.bridge_ready() or not cfg.bridge_enrollment_secret:
        raise RuntimeError("Usanidi haujakamilika. Hakikisha owner phone, Bridge URL, Device Token na Enrollment Secret vipo kwenye .env. AI provider unaweza kusanidi kupitia Dashboard baada ya Bridge kuunganishwa.")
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
