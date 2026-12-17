import tempfile
import unittest

from mayg.core import Store, is_sensitive_text, safe_ai_reply, normalize_number, parse_sms


class CoreTests(unittest.TestCase):
    def test_backup_only_ai_configuration_is_ready(self):
        from mayg.core import Config
        cfg = Config(
            owner_phone="",
            db_path=":memory:",
            poll_seconds=5,
            sms_batch_size=100,
            ai_primary_url="",
            ai_primary_key="",
            ai_primary_model="",
            ai_backup_url="https://backup.example",
            ai_backup_key="key",
            ai_backup_model="model",
            bridge_url="",
            bridge_device_id="device",
            bridge_device_token="",
            bridge_enrollment_secret="",
            request_timeout=35,
        )
        self.assertTrue(cfg.ai_ready())

    def test_default_owner_mode(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            self.assertEqual(store.get_conversation("+255712345678")["mode"], "owner")
            store.close()

    def test_delegation_persists(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            store.save_conversation(
                "+255712345678",
                mode="bot",
                session_started=1,
                last_activity=2,
                pending_due=None,
                pending_kind=None,
            )
            self.assertEqual(store.get_conversation("+255712345678")["mode"], "bot")
            store.close()

    def test_sensitive_filter(self):
        self.assertTrue(is_sensitive_text("Tuma OTP yako"))
        self.assertTrue(is_sensitive_text("CRDB mobile banking"))
        self.assertFalse(is_sensitive_text("Habari za leo?"))

    def test_reply_filter(self):
        self.assertFalse(safe_ai_reply("OTP: 123456"))
        self.assertTrue(safe_ai_reply("Nipo njiani, nitakujibu."))

    def test_parse_sms(self):
        message = parse_sms({
            "_id": 12,
            "number": "+255 712 345 678",
            "body": "Habari",
            "type": "inbox",
            "date": 1700000000000,
        })
        self.assertEqual(message["id"], "termux:12")
        self.assertEqual(message["direction"], "in")
        self.assertEqual(message["number"], "+255712345678")

    def test_allowed_tanzanian_mobile_number_formats(self):
        from mayg.core import is_allowed_phone_number
        for number in ("0712345678", "0612345678", "+255712345678",
                       "+255612345678", "255712345678", "255612345678"):
            with self.subTest(number=number):
                self.assertTrue(is_allowed_phone_number(number))
        for number in ("100", "15257", "2726", "123456", "+254712345678",
                       "0812345678", "255812345678"):
            with self.subTest(number=number):
                self.assertFalse(is_allowed_phone_number(number))

    def test_short_code_sms_is_rejected_before_storage_or_commands(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5, sms_batch_size=100,
                ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            calls = []
            bot._handle_owner = lambda *args, **kwargs: calls.append(args)
            bot._process_sms({"_id": 1, "number": "100", "body": ".anza",
                              "type": "inbox", "date": 1700000000000})
            self.assertEqual(calls, [])
            self.assertEqual(bot.store.message_count("100"), 0)
            bot.store.close()

    def test_number(self):
        self.assertEqual(normalize_number("00 255 712-345-678"), "+255712345678")

    def test_owner_command_sms_is_deduplicated(self):
        from mayg.core import Config, MAYGBot

        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="",
                db_path=d + "/db.sqlite3",
                poll_seconds=5,
                sms_batch_size=100,
                ai_primary_url="",
                ai_primary_key="",
                ai_primary_model="",
                ai_backup_url="",
                ai_backup_key="",
                ai_backup_model="",
                bridge_url="",
                bridge_device_id="mayg-test",
                bridge_device_token="device-token",
                bridge_enrollment_secret="enroll-secret",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            bot.store.set("owner_phone", "+255700000000")
            bot.store.set("owner_verified", "1")
            calls = []
            bot._handle_owner = lambda body, sender=None, role="owner": calls.append(body)
            raw = {
                "_id": 999,
                "number": "+255700000000",
                "body": ".simama",
                "type": "inbox",
                "date": 1700000000000,
            }
            bot._process_sms(raw)
            bot._process_sms(raw)
            self.assertEqual(calls, [".simama"])
            bot.store.close()

    def test_contact_language_profiles_are_isolated_by_phone_number(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            import time
            now = time.time()
            store.add_message("p1", "+255712345678", "out", "Poa bro, nipo sawa", now, "owner_manual")
            store.add_message("p2", "+255712345678", "in", "Habari za leo?", now, "contact")
            store.add_message("a1", "+255713345678", "out", "Hello, thanks for calling", now, "owner_manual")
            store.add_message("a2", "+255713345678", "in", "Good morning, how are you?", now, "contact")
            peter = store.contact_intelligence_profile("+255712345678")
            asha = store.contact_intelligence_profile("+255713345678")
            self.assertEqual(peter["language"], "Kiswahili")
            self.assertEqual(peter["incoming_language"], "Kiswahili")
            self.assertEqual(asha["language"], "Kiingereza")
            self.assertEqual(asha["incoming_language"], "Kiingereza")
            store.close()

    def test_contact_profile_does_not_learn_sensitive_messages(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            import time
            store.add_message("sensitive-style", "+255712345678", "out",
                              "OTP yako ni 123456", time.time(), "owner_manual", True)
            profile = store.contact_intelligence_profile("+255712345678")
            self.assertEqual(profile["examples"], 0)
            self.assertEqual(profile["language"], "haijabainika")
            store.close()

    def test_ai_context_does_not_duplicate_triggering_sms(self):
        from mayg.core import AIEngine

        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            import time
            store.add_message(
                "in-1",
                "+255712345678",
                "in",
                "Habari?",
                time.time(),
                "contact",
            )
            messages = AIEngine(None, store).messages_for("+255712345678", "Habari?")
            user_messages = [message for message in messages if message["role"] == "user"]
            self.assertEqual(len(user_messages), 1)
            self.assertIn("Habari?", user_messages[0]["content"])
            store.close()


    def test_free_model_parser_requires_explicit_zero_input_and_output_prices(self):
        from mayg.ai_manager import parse_free_models
        payload = {"data": [
            {"id": "free-one", "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "paid", "pricing": {"prompt": "0.1", "completion": "0"}},
            {"id": "unknown", "pricing": {"prompt": "0"}},
            {"id": "missing-pricing"},
        ]}
        self.assertEqual(parse_free_models(payload), ["free-one"])

    def test_free_model_parser_rejects_unverified_provider_metadata(self):
        from mayg.ai_manager import parse_free_models
        self.assertEqual(parse_free_models({"data": [{"id": "maybe-free"}]}), [])

    def test_free_model_parser_excludes_audio_only_models(self):
        from mayg.ai_manager import parse_free_models
        payload = {"data": [
            {"id": "google/lyria-3-pro-preview", "pricing": {"prompt": "0", "completion": "0"}},
            {"id": "text-model", "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"output_modalities": ["text"]}},
            {"id": "audio-only", "pricing": {"prompt": "0", "completion": "0"},
             "architecture": {"output_modalities": ["audio"]}},
        ]}
        self.assertEqual(parse_free_models(payload), ["text-model"])

    def test_ai_ready_requires_api_credentials_but_not_fixed_model_id(self):
        from mayg.core import Config
        cfg = Config(
            owner_phone="", db_path=":memory:", poll_seconds=5, sms_batch_size=100,
            ai_primary_url="https://openrouter.ai/api/v1", ai_primary_key="secret",
            ai_primary_model="", ai_backup_url="", ai_backup_key="", ai_backup_model="",
            bridge_url="", bridge_device_id="device", bridge_device_token="",
            bridge_enrollment_secret="", request_timeout=35,
        )
        self.assertTrue(cfg.ai_ready())



    def test_sensitive_messages_are_excluded_from_ai_context(self):
        from mayg.core import AIEngine
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            import time
            now = time.time()
            store.add_message("safe", "+255712345678", "in", "Habari?", now - 10, "contact")
            store.add_message("sensitive", "+255712345678", "in", "OTP 123456", now - 5, "contact", True)
            messages = AIEngine(None, store).messages_for("+255712345678")
            combined = " ".join(x["content"] for x in messages)
            self.assertIn("Habari?", combined)
            self.assertNotIn("123456", combined)
            store.close()

    def test_start_command_requires_a_verified_free_model(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5, sms_batch_size=100,
                ai_primary_url="https://openrouter.ai/api/v1", ai_primary_key="key", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            bot.store.set("owner_verified", "1")
            replies = []
            bot.reply_owner = replies.append
            bot.ai.discover_models = lambda force=False: []
            bot._handle_owner(".anza")
            self.assertFalse(bot.active())
            self.assertTrue(replies)
            bot.store.close()


    def test_assistant_number_is_routed_with_assistant_role(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5, sms_batch_size=100,
                ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            bot.store.set("owner_phone", "+255700000000")
            bot.store.set("owner_verified", "1")
            bot.store.set("owner_assistant_phone", "+255753042791")
            calls = []
            bot._handle_owner = lambda body, sender=None, role="owner": calls.append((body, sender, role))
            raw = {"_id": 1001, "number": "+255753042791", "body": ".jaribu modeli zote",
                   "type": "inbox", "date": 1700000000000}
            bot._process_sms(raw)
            self.assertEqual(calls, [(".jaribu modeli zote", "+255753042791", "assistant")])
            bot.store.close()

    def test_assistant_cannot_change_env_or_owner_settings(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5, sms_batch_size=100,
                ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            bot.store.set("owner_phone", "+255700000000")
            bot.store.set("owner_verified", "1")
            sent = []
            bot.reply_owner = sent.append
            bot._handle_owner(".env api-key bad", sender="+255753042791", role="assistant")
            self.assertIn("Ruhusa imekataliwa", sent[-1])
            bot._handle_owner(".mmiliki badilisha +255711111111", sender="+255753042791", role="assistant")
            self.assertIn("Ruhusa imekataliwa", sent[-1])
            self.assertEqual(bot.store.get("owner_phone"), "+255700000000")
            bot.store.close()

    def test_unverified_owner_assistant_is_denied(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(
                owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5, sms_batch_size=100,
                ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35,
            )
            bot = MAYGBot(cfg)
            bot.store.set("owner_phone", "+255700000000")
            bot.store.set("owner_assistant_phone", "+255753042791")
            sent = []
            bot.reply_owner = sent.append
            raw = {"_id": 1002, "number": "+255753042791", "body": ".anza",
                   "type": "inbox", "date": 1700000000000}
            bot._process_sms(raw)
            self.assertFalse(bot.active())
            self.assertEqual(len(sent), 1)
            self.assertIn("haijathibitishwa", sent[0])
            bot.store.close()

    def test_bridge_requests_send_cloudflare_compatible_headers(self):
        from unittest.mock import MagicMock, patch
        from mayg.core import BridgeClient, Config

        cfg = Config(
            owner_phone="", db_path=":memory:", poll_seconds=5, sms_batch_size=100,
            ai_primary_url="", ai_primary_key="", ai_primary_model="",
            ai_backup_url="", ai_backup_key="", ai_backup_model="",
            bridge_url="https://bridge.example", bridge_device_id="mayg-test-device",
            bridge_device_token="device-token", bridge_enrollment_secret="enroll-secret",
            request_timeout=10,
        )
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"ok":true}'
        with patch("mayg.core.urllib.request.urlopen", return_value=response) as urlopen:
            result = BridgeClient(cfg).request(
                "POST", "/api/device/enroll",
                {"device_id": cfg.bridge_device_id, "device_token": cfg.bridge_device_token},
                bootstrap=True,
            )

        self.assertTrue(result["ok"])
        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header("User-agent"), "MAYG-Termux/1.0")
        self.assertEqual(request.get_header("Accept"), "application/json")
        self.assertEqual(request.get_header("Authorization"), "Bearer enroll-secret")


    def test_recent_messages_since_limits_history_to_three_day_window(self):
        import time
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            now = time.time()
            store.add_message("old", "+255712345678", "in", "Old message", now - 4*86400, "import")
            store.add_message("recent", "+255712345678", "in", "Recent message", now - 2*86400, "import")
            rows = store.recent_messages_since("+255712345678", now - 3*86400)
            self.assertEqual([row["id"] for row in rows], ["recent"])
            store.close()

    def test_ai_context_excludes_messages_older_than_thirty_days(self):
        import time
        from mayg.core import AIEngine
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            now = time.time()
            store.add_message("old", "+255712345678", "in", "Mazungumzo ya zamani", now - 31*86400, "import")
            store.add_message("recent", "+255712345678", "in", "Mazungumzo ya karibuni", now - 2*86400, "import")
            combined = " ".join(x["content"] for x in AIEngine(None, store).messages_for("+255712345678"))
            self.assertNotIn("Mazungumzo ya zamani", combined)
            self.assertIn("Mazungumzo ya karibuni", combined)
            store.close()


    def test_ai_identity_uses_verified_owner_number_for_martin(self):
        from mayg.core import AIEngine
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            store.set("owner_phone", "+255712345678")
            store.set("owner_verified", "1")
            owner_context = " ".join(x["content"] for x in AIEngine(None, store).messages_for("+255712345678"))
            other_context = " ".join(x["content"] for x in AIEngine(None, store).messages_for("+255713333333"))
            self.assertIn("Martin halisi", owner_context)
            self.assertNotIn("Martin halisi", other_context)
            store.close()

    def test_chat_rejects_null_model_content_instead_of_string_none(self):
        from unittest.mock import patch
        from mayg.core import AIEngine, Config
        import json
        from io import BytesIO
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def read(self): return json.dumps({"choices":[{"message":{"content":None}}]}).encode()
        with tempfile.TemporaryDirectory() as d:
            cfg=Config(owner_phone="",db_path=d+"/db.sqlite3",poll_seconds=5,sms_batch_size=100,
                ai_primary_url="https://provider.example/v1",ai_primary_key="secret",ai_primary_model="",
                ai_backup_url="",ai_backup_key="",ai_backup_model="",bridge_url="",bridge_device_id="device",
                bridge_device_token="",bridge_enrollment_secret="",request_timeout=35)
            engine=AIEngine(cfg,Store(cfg.db_path))
            with patch("urllib.request.urlopen",return_value=Response()):
                with self.assertRaisesRegex(RuntimeError,"content=null"):
                    engine._chat(cfg.ai_primary_url,"secret","free/test",[{"role":"user","content":"Hi"}])

    def test_ai_health_tracks_success_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            store = Store(d + "/db.sqlite3")
            store.log_ai("+255712345678", "https://api.example", "free-model", "primary", True, 120)
            store.log_ai("+255712345678", "https://api.example", "free-model", "primary", False, 400, "timeout")
            health = store.ai_health()
            self.assertEqual(health["total"], 2)
            self.assertEqual(health["successes"], 1)
            self.assertEqual(health["failures"], 1)
            self.assertEqual(health["performance"][0]["avg_latency_ms"], 260)
            store.close()

    def test_grouped_command_help_lists_domains_and_ai_commands(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5,
                sms_batch_size=100, ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35)
            bot = MAYGBot(cfg)
            bot.store.set("owner_verified", "1")
            replies = []
            bot.reply_owner = replies.append
            bot._handle_owner_command(".msaada")
            self.assertIn("diagnostics", replies[-1])
            bot._handle_owner_command(".msaada ai")
            self.assertIn(".ai jaribu", replies[-1])
            bot.store.close()

    def test_assistant_can_read_status_but_cannot_open_env(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5,
                sms_batch_size=100, ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35)
            bot = MAYGBot(cfg)
            bot.store.set("owner_verified", "1")
            replies = []
            bot.reply_owner = replies.append
            bot._handle_owner_command(".mmiliki hali", role="assistant")
            self.assertNotIn("Ruhusa imekataliwa", replies[-1])
            bot._handle_owner_command(".env", role="assistant")
            self.assertIn("Ruhusa imekataliwa", replies[-1])
            bot.store.close()

    def test_security_blocked_contact_is_not_sent_to_ai(self):
        from mayg.core import Config, MAYGBot
        import time
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5,
                sms_batch_size=100, ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35)
            bot = MAYGBot(cfg)
            bot.store.set("owner_verified", "1")
            bot.store.set("auto_replies_active", "1")
            bot.store.set("security_blocked_numbers", '["+255712345678"]')
            calls = []
            bot._send_ai = lambda *args: calls.append(args)
            bot.bridge.event = lambda event: None
            bot._incoming({"id":"blocked-1","number":"+255712345678","body":"Habari",
                           "sent_at":time.time()})
            self.assertEqual(calls, [])
            self.assertEqual(bot.store.message_count("+255712345678"), 1)
            bot.store.close()

    def test_owner_verification_command_accepts_matching_challenge(self):
        from mayg.core import Config, MAYGBot
        with tempfile.TemporaryDirectory() as d:
            cfg = Config(owner_phone="", db_path=d + "/db.sqlite3", poll_seconds=5,
                sms_batch_size=100, ai_primary_url="", ai_primary_key="", ai_primary_model="",
                ai_backup_url="", ai_backup_key="", ai_backup_model="", bridge_url="",
                bridge_device_id="device", bridge_device_token="", bridge_enrollment_secret="",
                request_timeout=35)
            bot = MAYGBot(cfg)
            bot.store.set("owner_challenge", "123456")
            replies = []
            bot.reply_owner = replies.append
            bot._handle_owner_command(".thibitisha 123456")
            self.assertTrue(bot.verified())
            self.assertIn("amethibitishwa", replies[-1])
            bot.store.close()


    def test_ai_model_test_records_successful_provider_model(self):
        from mayg.core import AIEngine, Config
        with tempfile.TemporaryDirectory() as d:
            cfg=Config(owner_phone="",db_path=d+"/db.sqlite3",poll_seconds=5,sms_batch_size=100,
                ai_primary_url="https://provider.example/v1",ai_primary_key="secret",ai_primary_model="",
                ai_backup_url="",ai_backup_key="",ai_backup_model="",bridge_url="",bridge_device_id="device",
                bridge_device_token="",bridge_enrollment_secret="",request_timeout=35)
            store=Store(cfg.db_path); engine=AIEngine(cfg,store)
            engine.discover_models=lambda force=False:[{"base":cfg.ai_primary_url,"key":"secret","model":"free/test","provider":"primary"}]
            engine._chat=lambda base,key,model,messages,timeout=None:"Jibu la majaribio."
            result=engine.test_model("Habari","free/test",cfg.ai_primary_url)
            self.assertTrue(result["ok"])
            saved=__import__("json").loads(store.get("tested_free_models","[]"))
            self.assertEqual(saved[0]["model"],"free/test")
            self.assertTrue(saved[0]["ok"])
            store.close()

    def test_ai_test_all_supports_batches_and_keeps_prior_results(self):
        from mayg.core import AIEngine, Config
        with tempfile.TemporaryDirectory() as d:
            cfg=Config(owner_phone="",db_path=d+"/db.sqlite3",poll_seconds=5,sms_batch_size=100,
                ai_primary_url="https://provider.example/v1",ai_primary_key="secret",ai_primary_model="",
                ai_backup_url="",ai_backup_key="",ai_backup_model="",bridge_url="",bridge_device_id="device",
                bridge_device_token="",bridge_enrollment_secret="",request_timeout=35)
            store=Store(cfg.db_path); engine=AIEngine(cfg,store)
            engine.discover_models=lambda force=False:[
                {"base":cfg.ai_primary_url,"key":"secret","model":"free/one","provider":"primary"},
                {"base":cfg.ai_primary_url,"key":"secret","model":"free/two","provider":"primary"},
                {"base":cfg.ai_primary_url,"key":"secret","model":"free/three","provider":"primary"}]
            engine._chat=lambda base,key,model,messages,timeout=None:"Jibu fupi."
            first=engine.test_all("Eleza MAYG",2,0)
            second=engine.test_all("Eleza MAYG",2,first["next_offset"])
            self.assertEqual(first["tested"],2)
            self.assertEqual(first["next_offset"],2)
            self.assertIsNone(second["next_offset"])
            saved=__import__("json").loads(store.get("tested_free_models","[]"))
            self.assertEqual(len(saved),3)
            self.assertTrue(all(x["ok"] for x in saved))
            store.close()

    def test_model_selection_is_rejected_until_model_passes_test(self):
        from mayg.core import Config, MAYGBot
        import json
        with tempfile.TemporaryDirectory() as d:
            cfg=Config(owner_phone="",db_path=d+"/db.sqlite3",poll_seconds=5,sms_batch_size=100,
                ai_primary_url="https://provider.example/v1",ai_primary_key="secret",ai_primary_model="",
                ai_backup_url="",ai_backup_key="",ai_backup_model="",bridge_url="",
                bridge_device_id="device",bridge_device_token="",bridge_enrollment_secret="",request_timeout=35)
            bot=MAYGBot(cfg)
            candidate={"base":cfg.ai_primary_url,"key":"secret","model":"free/model","provider":"primary"}
            bot.ai.discover_models=lambda force=False:[candidate]
            queue=[{"id":"select-1","kind":"ai_model_select","payload":{"base":cfg.ai_primary_url,"model":"free/model"}}]
            results=[]
            bot.bridge.poll=lambda:queue
            bot.bridge.ack=lambda cid,success,message="":results.append((success,message))
            bot._bridge_commands()
            self.assertFalse(results[-1][0])
            self.assertIn("Jaribu modeli hii kwanza",results[-1][1])
            bot.store.set("tested_free_models",json.dumps([{"base":cfg.ai_primary_url,"model":"free/model","ok":True,"tested_at":__import__("time").time()}]))
            results.clear()
            bot._bridge_commands()
            self.assertTrue(results[-1][0])
            self.assertEqual(bot.store.get("active_free_model"),cfg.ai_primary_url+"|free/model")
            bot.store.close()


if __name__ == "__main__":
    unittest.main()


    def test_live_reply_fails_over_across_distinct_providers(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from mayg.core import AIEngine

        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            engine = AIEngine(SimpleNamespace(request_timeout=35), store)
            candidates = [
                {"base": "https://one.example/v1", "model": "one/main", "provider": "Provider One", "key": "k1"},
                {"base": "https://one.example/v1", "model": "one/backup", "provider": "Provider One", "key": "k1"},
                {"base": "https://two.example/v1", "model": "two/main", "provider": "Provider Two", "key": "k2"},
                {"base": "https://three.example/v1", "model": "three/main", "provider": "Provider Three", "key": "k3"},
            ]
            store.set("active_free_model", "https://one.example/v1|one/main")
            store.set("feedback_free_model", "https://two.example/v1|two/main")
            engine.messages_for = lambda number, new_message=None: []
            engine.discover_models = lambda: list(candidates)
            attempts = []

            def guarded_chat(base, key, model, messages, timeout=None):
                attempts.append((base, model))
                if len(attempts) < 3:
                    raise RuntimeError("provider temporary failure")
                return "Jibu limefaulu."

            engine._guarded_chat = guarded_chat
            with patch("random.shuffle", lambda items: None):
                answer = engine.reply("+255712345678", "Habari")

            self.assertEqual(answer, "Jibu limefaulu.")
            self.assertEqual(
                [base for base, _ in attempts],
                ["https://one.example/v1", "https://two.example/v1", "https://three.example/v1"]
            )
            self.assertEqual(len({base for base, _ in attempts}), len(attempts))
            store.close()


class AIModelCacheIsolationTests(unittest.TestCase):
    def test_provider_discovery_does_not_overwrite_global_cache(self):
        from unittest.mock import patch, MagicMock
        from mayg.core import AIEngine, Store
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/cache.sqlite3")
            cfg=MagicMock()
            cfg.ai_primary_url=""
            cfg.ai_primary_key=""
            cfg.ai_backup_url=""
            cfg.ai_backup_key=""
            cfg.request_timeout=5
            engine=AIEngine(cfg,store)
            with patch("mayg.providers.configured_provider_credentials", return_value=[]), \
                 patch("mayg.providers.provider_spec", return_value={"api_style":"gemini"}), \
                 patch("mayg.ai_manager.discover_free_models", return_value=[]), \
                 patch("mayg.provider_catalog.discover_provider_catalog", return_value={"models":[]}):
                engine.discover_models(force=True,provider_id="gemini")
                engine.discover_models(force=True)
            self.assertTrue(store.get("free_model_candidates_v4:gemini"))
            self.assertTrue(store.get("free_model_candidates_v4:all"))
            store.close()


class StrictAIUsageGuardTests(unittest.TestCase):
    def test_provider_daily_limit_blocks_thirty_first_call(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(30):
                store.reserve_ai_call("https://groq.example",now=now+i*61)
            with self.assertRaisesRegex(RuntimeError,"30 kwa siku"):
                store.reserve_ai_call("https://groq.example",now=now+30*61)
            store.close()

    def test_discovery_budget_can_be_separate_from_chat_budget(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(4):
                store.reserve_ai_call("https://catalog.example",now=now,max_per_minute=12,usage_class="discovery")
            store.reserve_ai_call("https://chat.example",now=now)
            for i in range(3):
                store.reserve_ai_call("https://chat.example",now=now)
            with self.assertRaisesRegex(RuntimeError,"4 kwa dakika"):
                store.reserve_ai_call("https://chat.example",now=now)
            store.close()

    def test_discovery_minute_budget_is_isolated_per_provider(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(12):
                store.reserve_ai_call("https://gemini.example",now=now,
                                      max_per_minute=12,usage_class="discovery")
            # Reaching Gemini's catalog limit must not block another provider.
            store.reserve_ai_call("https://openrouter.example",now=now,
                                  max_per_minute=12,usage_class="discovery")
            with self.assertRaisesRegex(RuntimeError,"12 kwa dakika"):
                store.reserve_ai_call("https://gemini.example",now=now,
                                      max_per_minute=12,usage_class="discovery")
            store.close()

    def test_provider_cooldown_blocks_requests(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            store.cooldown_ai_provider("https://gemini.example",seconds=3600,reason="429")
            with self.assertRaisesRegex(RuntimeError,"cooldown"):
                store.reserve_ai_call("https://gemini.example")
            store.close()

    def test_global_daily_limit_blocks_sixty_first_call(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(60):
                store.reserve_ai_call("provider-"+str(i),now=now+i*61)
            with self.assertRaisesRegex(RuntimeError,"60 ya AI kwa siku"):
                store.reserve_ai_call("provider-new",now=now+60*61)
            store.close()

    def test_legacy_usage_rows_still_count_toward_chat_daily_limit(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(60):
                store.db.execute("INSERT INTO ai_usage(provider,created_at) VALUES(?,?)",("legacy-provider-"+str(i),now-(60-i)*61))
            store.db.commit()
            with self.assertRaisesRegex(RuntimeError,"60 ya AI kwa siku"):
                store.reserve_ai_call("new-provider",now=now,max_per_minute=100)
            store.close()

    def test_discovery_daily_budget_is_independent_of_chat_daily_budget(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/guard.sqlite3")
            now=1_800_000_000
            for i in range(60):
                store.reserve_ai_call("chat-provider-"+str(i),now=now+i*61)
            for i in range(120):
                store.reserve_ai_call("discovery-provider-"+str(i),now=now+i*61,
                                      max_per_minute=200,usage_class="discovery")
            with self.assertRaisesRegex(RuntimeError,"120 ya discovery kwa siku"):
                store.reserve_ai_call("discovery-over-limit",now=now+120*61,
                                      max_per_minute=200,usage_class="discovery")
            store.close()



class PlaygroundUsageIsolationTests(unittest.TestCase):
    def test_playground_budget_is_separate_from_sms_chat_budget(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/usage.sqlite3")
            now=1_800_000_000
            for i in range(60):
                store.reserve_ai_call("https://provider-"+str(i)+".example",now=now+i*61)
            # Playground remains usable after the SMS/chat budget is exhausted.
            store.reserve_ai_call("https://provider.example",now=now+60*61,
                                  max_per_minute=4,usage_class="playground")
            store.close()

    def test_playground_has_its_own_daily_limit(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/usage.sqlite3")
            now=1_800_000_000
            for i in range(30):
                store.reserve_ai_call("https://provider.example",now=now+i*61,
                                      max_per_minute=4,usage_class="playground")
            with self.assertRaisesRegex(RuntimeError,"30 ya Playground kwa siku"):
                store.reserve_ai_call("https://provider.example",now=now+30*61,
                                      max_per_minute=4,usage_class="playground")
            # Playground exhaustion must not block normal SMS/chat usage.
            store.reserve_ai_call("https://provider.example",now=now+31*61)
            store.close()

    def test_playground_provider_limit_does_not_consume_chat_provider_limit(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/usage.sqlite3")
            now=1_800_000_000
            for i in range(10):
                store.reserve_ai_call("https://provider.example",now=now+i*61,
                                      max_daily=10,usage_class="playground")
            store.reserve_ai_call("https://provider.example",now=now+10*61,
                                  max_daily=10,usage_class="chat")
            store.close()

    def test_playground_prompt_marks_requests_as_playground_usage(self):
        from types import SimpleNamespace
        from mayg.core import AIEngine
        with tempfile.TemporaryDirectory() as d:
            store=Store(d+"/usage.sqlite3")
            engine=AIEngine(SimpleNamespace(request_timeout=10),store)
            engine.discover_models=lambda: [
                {"base":"https://provider.example/v1","key":"test-key",
                 "model":"free/test","provider":"Test Provider"}
            ]
            calls=[]
            def guarded(*args,**kwargs):
                calls.append(kwargs.get("usage_class","chat"))
                return "Nipo salama."
            engine._guarded_chat=guarded
            result=engine.test_prompt("Oya vipi")
            self.assertEqual(result["answer"],"Nipo salama.")
            self.assertEqual(calls,["playground"])
            store.close()

class AIMultiModelFallbackTests(unittest.TestCase):
    def test_live_reply_falls_back_to_another_model_on_the_same_provider(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from mayg.core import AIEngine

        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/mayg.sqlite3")
            engine = AIEngine(SimpleNamespace(request_timeout=15), store)
            base = "https://openrouter.ai/api/v1"
            candidates = [
                {"base": base, "model": "provider/bad-model", "provider": "OpenRouter", "key": "test-key"},
                {"base": base, "model": "provider/good-model", "provider": "OpenRouter", "key": "test-key"},
                {"base": base, "model": "provider/backup-model", "provider": "OpenRouter", "key": "test-key"},
            ]
            engine.messages_for = lambda number, new_message=None: []
            engine.discover_models = lambda: list(candidates)
            attempts = []

            def guarded_chat(base_url, key, model, messages, timeout=None, usage_class="chat"):
                attempts.append(model)
                if model == "provider/bad-model":
                    raise RuntimeError("AI HTTP 400: tool-call-only model")
                return "Nimejibu kwa mafanikio."

            engine._guarded_chat = guarded_chat
            with patch("random.shuffle", lambda items: None):
                answer = engine.reply("+255712345678", "Habari")

            self.assertEqual(answer, "Nimejibu kwa mafanikio.")
            self.assertEqual(attempts, ["provider/bad-model", "provider/good-model"])
            self.assertEqual(store.get("active_free_model"), base + "|provider/good-model")
            store.close()

    def test_playground_tries_second_model_from_the_same_provider(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from mayg.core import AIEngine

        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/playground.sqlite3")
            engine = AIEngine(SimpleNamespace(request_timeout=10), store)
            base = "https://openrouter.ai/api/v1"
            engine.discover_models = lambda: [
                {"base": base, "model": "provider/bad-model", "provider": "OpenRouter", "key": "test-key"},
                {"base": base, "model": "provider/good-model", "provider": "OpenRouter", "key": "test-key"},
            ]
            attempts = []

            def guarded_chat(base_url, key, model, messages, timeout=None, usage_class="chat"):
                attempts.append((model, timeout, usage_class))
                if model == "provider/bad-model":
                    raise RuntimeError("AI HTTP 400: model cannot answer ordinary chat")
                return "Jibu la majaribio limefanikiwa."

            engine._guarded_chat = guarded_chat
            with patch("random.shuffle", lambda items: None):
                result = engine.test_prompt("Habari MAYG")

            self.assertEqual(result["model"], "provider/good-model")
            self.assertEqual(attempts[0][0], "provider/bad-model")
            self.assertEqual(attempts[1], ("provider/good-model", 10, "playground"))
            store.close()

    def test_provider_changes_invalidate_global_and_scoped_model_caches(self):
        from types import SimpleNamespace
        from mayg.core import AIEngine
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/cache.sqlite3")
            engine = AIEngine(SimpleNamespace(request_timeout=10), store)
            for scope in ("all", "openrouter", "groq", "gemini", "cloudflare", "sambanova", "cohere"):
                store.set("free_model_candidates_v4:" + scope, '{"checked_at":9999999999}')
            engine.invalidate_model_cache()
            for scope in ("all", "openrouter", "groq", "gemini", "cloudflare", "sambanova", "cohere"):
                self.assertEqual(store.get("free_model_candidates_v4:" + scope), "{}")
            store.close()



class ContactTopicMemoryTests(unittest.TestCase):
    def test_repeated_topics_are_saved_per_contact_and_never_mixed(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/topics.sqlite3")
            a = "+255712345678"
            b = "+255713456789"
            for i, body in enumerate(("Kesho tunaenda kazini", "Kazi imekuwa nyingi leo")):
                store.add_message("a-in-" + str(i), a, "in", body, 100 + i, "contact")
            for i, body in enumerate(("Umeona mechi ya jana", "Timu yetu imeshinda mechi")):
                store.add_message("b-in-" + str(i), b, "in", body, 200 + i, "contact")
            profile_a = store.contact_intelligence_profile(a)
            profile_b = store.contact_intelligence_profile(b)
            self.assertIn("kazi", profile_a["topics_summary"])
            self.assertNotIn("michezo", profile_a["topics_summary"])
            self.assertIn("michezo", profile_b["topics_summary"])
            self.assertNotIn("kazi", profile_b["topics_summary"])
            store.close()

    def test_sensitive_messages_do_not_create_topic_memory(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory + "/topics-sensitive.sqlite3")
            number = "+255712345678"
            store.add_message("secret-1", number, "in", "OTP 123456 kwa akaunti", 100, "contact", True)
            store.add_message("secret-2", number, "in", "Nitumie password ya simu", 101, "contact", True)
            profile = store.contact_intelligence_profile(number)
            self.assertEqual(profile["topics_summary"], "")
            store.close()
