"""Switch only the camera service. Never hold the motion lock across systemctl."""
import subprocess
import threading
from pathlib import Path

SIZES = {1080:1920, 720:1280, 480:640, 360:640}


def restart_camera(height):
    path = Path('/run/origincar-camera-size')
    tmp = path.with_suffix('.tmp')
    tmp.write_text(f'{SIZES[height]}x{height}\n')
    tmp.replace(path)
    subprocess.run(['systemctl','restart','origincar-drive@camera.service'],
                   check=True, timeout=18)


class NativeCamera:
    def __init__(self, gate, lock, restart=restart_camera):
        self.gate, self.lock, self.restart = gate, lock, restart
        self.height = self.target = None
        self.busy = False
        self.arrived = threading.Event()

    def frame(self, stamp, data, height):
        with self.lock:
            self.height = height
            if self.busy:
                if height == self.target:
                    self.arrived.set()
                return
            self.gate.video(stamp, data)

    def apply(self, height):
        with self.lock:
            self.target = height
            self.arrived.clear()
        try:
            self.restart(height)
            return self.arrived.wait(16)
        except (OSError, subprocess.SubprocessError) as exc:
            print('Camera restart failed', exc, flush=True)
            return False

    def switch(self, height, active=lambda: True):
        if type(height) is not int or height not in SIZES:
            return 400
        with self.lock:
            if self.busy or self.gate.owner or not active():
                return 409
            if height == self.height and self.gate.frames:
                return 200
            previous = self.height or 1080
            self.busy = True
            # With no valid frame, Gate.ready() rejects every arm request.
            self.gate.frames.clear()
            self.gate.jpeg = None
        try:
            if self.apply(height):
                return 200
            self.apply(previous)
            return 503
        finally:
            with self.lock:
                self.busy = False
                self.target = None
