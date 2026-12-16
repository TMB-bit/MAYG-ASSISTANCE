import tempfile
import unittest
from mayg.core import Store, is_sensitive_text, safe_ai_reply, normalize_number, parse_sms

class CoreTests(unittest.TestCase):
    def test_default_owner_mode(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d+"/db.sqlite3"); self.assertEqual(s.get_conversation("+255712345678")["mode"],"owner"); s.close()
    def test_delegation_persists(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d+"/db.sqlite3"); s.save_conversation("+255712345678",mode="bot",session_started=1,last_activity=2,pending_due=None,pending_kind=None)
            self.assertEqual(s.get_conversation("+255712345678")["mode"],"bot"); s.close()
    def test_sensitive_filter(self):
        self.assertTrue(is_sensitive_text("Tuma OTP yako")); self.assertTrue(is_sensitive_text("CRDB mobile banking"))
        self.assertFalse(is_sensitive_text("Habari za leo?"))
    def test_reply_filter(self):
        self.assertFalse(safe_ai_reply("OTP: 123456")); self.assertTrue(safe_ai_reply("Nipo njiani, nitakujibu."))
    def test_parse_sms(self):
        m=parse_sms({"_id":12,"number":"+255 712 345 678","body":"Habari","type":"inbox","date":1700000000000})
        self.assertEqual(m["id"],"termux:12"); self.assertEqual(m["direction"],"in")
        self.assertEqual(m["number"],"+255712345678")
    def test_number(self):
        self.assertEqual(normalize_number("00 255 712-345-678"),"+255712345678")

if __name__=="__main__": unittest.main()
