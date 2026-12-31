from io import StringIO
from queue import Queue
from tempfile import TemporaryDirectory
from pathlib import Path
import json
import unittest

import serve_beta as beta


class AgentTests(unittest.TestCase):
    def test_agent_messages_are_filtered(self):
        events = Queue()
        beta.inspect_agent(StringIO('ignored\n{"msg":"started tunnel","url":"https://example.ngrok-free.dev"}\n'
                                    '{"err":"sensitive details ERR_NGROK_123"}\n'), events)
        self.assertEqual(events.get_nowait(), "https://example.ngrok-free.dev")
        self.assertEqual(events.get_nowait(), "ERR_NGROK_123")
        self.assertEqual(events.get_nowait(), "agent stopped")

    def test_heartbeat_contains_only_health_data(self):
        with TemporaryDirectory() as folder:
            home = Path(folder)
            beta.status(home, "degraded", beta.LOCAL, 2)
            self.assertEqual(json.loads((home / "status.json").read_text())["failures"], 2)
            beta.status(home, "stopped")
            self.assertIsNone(json.loads((home / "status.json").read_text())["origin"])


if __name__ == "__main__":
    unittest.main()
