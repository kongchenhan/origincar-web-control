import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest


from camera_watch import attached

class CameraWatchTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.link = self.root / 'camera'
        self.link.symlink_to('/dev/null')
        self.ready = self.root / 'ready'

    def start(self):
        # A stand-in for a driver which stays alive after USB removal.
        driver = """
import pathlib, signal, sys
signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
pathlib.Path('ready').write_text(sys.argv[-1])
signal.pause()
"""
        proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve().with_name('camera_watch.py')),
                                 str(self.link), sys.executable, '-c', driver], cwd=self.root)
        self.addCleanup(self.stop, proc)
        for _ in range(100):
            if self.ready.exists() and self.ready.stat().st_size:
                break
            if proc.poll() is not None:
                break
            time.sleep(.03)
        self.assertTrue(self.ready.exists(), 'camera driver did not start')
        return proc

    def stop(self, proc):
        if proc.poll() is None:
            proc.send_signal(signal.SIGINT)
            proc.wait(timeout=6)

    def test_reconnect_uses_new_device(self):
        p = self.start()
        self.assertEqual(self.ready.read_text(), 'usb_video_device:=/dev/null')
        replacement = self.root / 'new'
        replacement.symlink_to('/dev/zero')
        replacement.replace(self.link)
        p.wait(timeout=3)
        self.ready.unlink()
        current = self.start()
        self.assertEqual(self.ready.read_text(), 'usb_video_device:=/dev/zero')
        time.sleep(.6)
        self.assertIsNone(current.poll())
        self.stop(current)
        self.assertEqual(current.returncode, 0)

    def test_reused_video_name(self):
        node = self.root / "video8"
        node.touch()
        with node.open() as original:
            self.assertTrue(attached(node, original.fileno()))
            node.unlink()
            node.touch()
            self.assertFalse(attached(node, original.fileno()))

    def test_unplug_stops_stale_driver(self):
        p = self.start()
        self.link.unlink()
        p.wait(timeout=3)
        self.assertFalse(os.path.exists(self.link))
