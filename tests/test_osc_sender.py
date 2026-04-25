import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from osc_sender import OSCSender


class TestOSCSender(unittest.TestCase):

    def test_send_note_sends_csound_ordered_params(self):
        sender = OSCSender()
        with patch("osc_sender.client.send_message") as send_message, patch("builtins.print"):
            sender.send_note(3, 72, 64, -1.0, 0.5)

        send_message.assert_called_once_with("/test", [3, 72.0, 64 / 127, 0.0, 0.5])


if __name__ == "__main__":
    unittest.main()
