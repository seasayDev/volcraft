"""Tests du contrôle audio VolCraft (sans matériel : parsing pactl synthétique)."""
import sys
import unittest
from unittest import mock

sys.path.insert(0, "/home/seasay/Projets/volcraft")

from volcraft.audio import AppStream, Sink, list_app_streams, list_sinks, set_sink_volume  # noqa: E402

SINKS_TXT = """
Sink #77
\tState: SUSPENDED
\tName: alsa_output.pci-0000_00_1f.3.analog-stereo
\tDescription: Built-in Audio Analog Stereo
\tMute: no
\tVolume: front-left: 65536 / 100% / 0.00 dB, front-right: 65536 / 100% / 0.00 dB
\tBase Volume: 65536 / 100% / 0.00 dB
"""
INPUTS_TXT = """
Sink Input #1362
\tSink: 77
\tMute: no
\tVolume: front-left: 65536 / 100% / 0.00 dB
\tapplication.name = "mpv"
\tapplication.process.id = "12345"
"""


class TestAudio(unittest.TestCase):
    def test_parse_sinks(self):
        with mock.patch("volcraft.audio._run", return_value=SINKS_TXT):
            sinks = list_sinks()
        self.assertEqual(len(sinks), 1)
        self.assertEqual(sinks[0].name, "alsa_output.pci-0000_00_1f.3.analog-stereo")
        self.assertEqual(sinks[0].volume_pct, 100.0)
        self.assertFalse(sinks[0].muted)

    def test_parse_apps(self):
        with mock.patch("volcraft.audio._run", return_value=INPUTS_TXT):
            apps = list_app_streams()
        self.assertEqual(len(apps), 1)
        self.assertEqual(apps[0].name, "mpv")
        self.assertEqual(apps[0].index, 1362)
        self.assertEqual(apps[0].pid, 12345)

    def test_volume_bornes(self):
        with mock.patch("subprocess.run") as run:
            run.return_value.returncode = 0
            self.assertTrue(set_sink_volume("x", 500.0))
            args = run.call_args[0][0]
            self.assertIn("500%", args)
            set_sink_volume("x", 900.0)
            args2 = run.call_args[0][0]
            self.assertIn("500%", args2)  # écrêté à MAX_PCT


if __name__ == "__main__":
    unittest.main()
