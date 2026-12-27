"""Exit on USB removal so systemd restarts just the camera with a fresh device."""
import os
import signal
import stat
import subprocess
import sys


def attached(link, fd):
    try:
        return os.path.samestat(os.stat(link), os.fstat(fd))
    except OSError:
        return False


def supervise(link, command):
    device = os.path.realpath(link)
    # Pin the device inode without opening a second V4L2 stream. A rapid
    # reconnect may reuse the very same /dev/videoN name.
    fd = os.open(device, os.O_PATH)
    try:
        if not stat.S_ISCHR(os.fstat(fd).st_mode) or not attached(link, fd):
            return 1
        driver = subprocess.Popen(command + ['usb_video_device:=' + device],
                                  start_new_session=True)
        try:
            while attached(link, fd):
                try:
                    return driver.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    pass
            print('Camera disconnected or replaced:', device, flush=True)
        finally:
            if driver.poll() is None:
                os.killpg(driver.pid, signal.SIGINT)
                try:
                    driver.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    os.killpg(driver.pid, signal.SIGKILL)
                    driver.wait()
        return 0
    finally:
        os.close(fd)


if __name__ == '__main__':
    try:
        sys.exit(supervise(sys.argv[1], sys.argv[2:]))
    except KeyboardInterrupt:
        sys.exit(0)
    except OSError as exc:
        sys.exit('Camera unavailable: ' + str(exc))
