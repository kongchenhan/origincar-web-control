"""Use low latency Wi-Fi only for the lifetime of the onboard service."""
import subprocess
from contextlib import contextmanager

def iw(*args):
    try:
        return subprocess.check_output(
            ['/usr/sbin/iw','dev','wlan0',*args],text=True,timeout=2).strip()
    except (OSError,subprocess.SubprocessError) as exc:
        print('Wi-Fi power management unavailable:',exc)
        return None

@contextmanager
def low_latency(command=iw):
    restore=command('get','power_save')=='Power save: on'
    try:
        if restore:
            command('set','power_save','off')
        yield
    finally:
        if restore:
            command('set','power_save','on')
