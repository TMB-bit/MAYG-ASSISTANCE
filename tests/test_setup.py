import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main as mayg_main


class FirstRunProviderSetupTests(unittest.TestCase):
    def test_mayg_starts_with_bridge_even_when_ai_provider_is_not_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text(
                "\n".join([
                    "MAYG_OWNER_PHONE=+255712345678",
                    "MAYG_DB_PATH=" + str(root / "data" / "mayg.sqlite3"),
                    "MAYG_BRIDGE_URL=https://bridge.example",
                    "MAYG_DEVICE_ID=test-device",
                    "MAYG_DEVICE_TOKEN=test-device-token",
                    "MAYG_BRIDGE_ENROLLMENT_SECRET=test-enrollment-secret",
                ]) + "\n",
                encoding="utf-8",
            )
            fake_bot = Mock()
            fake_bot.store.close = Mock()
            with patch.dict(os.environ, {}, clear=True), \
                 patch("main.Path", Path), \
                 patch("main.MAYGBot", return_value=fake_bot) as bot_factory, \
                 patch("main.sys.argv", ["main.py"]), \
                 patch("main.os.chdir"):
                # Use the temporary .env without changing the test runner's working directory.
                with patch("main.Path.exists", autospec=True, side_effect=lambda self: True if str(self) == ".env" else Path.exists(self)):
                    with patch("main.load_dotenv", side_effect=lambda: os.environ.update({
                        "MAYG_OWNER_PHONE": "+255712345678",
                        "MAYG_DB_PATH": str(root / "data" / "mayg.sqlite3"),
                        "MAYG_BRIDGE_URL": "https://bridge.example",
                        "MAYG_DEVICE_ID": "test-device",
                        "MAYG_DEVICE_TOKEN": "test-device-token",
                        "MAYG_BRIDGE_ENROLLMENT_SECRET": "test-enrollment-secret",
                    })):
                        result = mayg_main.main()

            self.assertEqual(result, 0)
            bot_factory.assert_called_once()
            fake_bot.run.assert_called_once()
            fake_bot.store.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
