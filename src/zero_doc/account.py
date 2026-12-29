"""Bridge to the installed client's browser sign-in without handling credentials."""
import os
import subprocess
import threading

from .authoring import codex_command
from .package import ZeroDocError


def _options(folder):
    env = os.environ.copy()
    env.pop('CODEX_THREAD_ID', None)
    return dict(cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


class Account:
    """One browser sign-in per local server, shared by the editor and IRIS."""

    def __init__(self, folder):
        self.folder = folder
        self.lock = threading.Lock()
        self.child = None
        self.timer = None
        self.timed_out = False
        self.closed = False

    def _stop(self):
        if self.child is None:
            return
        self.timer.cancel()
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait(timeout=5)
        self.child = self.timer = None

    def _expire(self, child):
        with self.lock:
            if child is self.child and child.poll() is None:
                self._stop()
                self.timed_out = True

    def close(self):
        with self.lock:
            self.closed = True
            self._stop()

    def request(self, action='status'):
        """Only the state leaves the server. Never return output, paths or login URLs."""
        with self.lock:
            if self.closed:
                return 'unavailable'
            try:
                return self._request(action)
            except ZeroDocError:
                return 'unavailable'
            except (OSError, subprocess.SubprocessError):
                return 'error'

    def _request(self, action):
        if action == 'cancel':
            self._stop()
        if self.child is not None:
            code = self.child.poll()
            if code is None:
                return 'pending'
            self._stop()
            if code != 0 and action == 'status':
                return 'failed'
        if self.timed_out:
            self.timed_out = False
            if action == 'status':
                return 'timeout'

        command = codex_command()
        options = _options(self.folder)
        if action == 'logout':
            result = subprocess.run([*command, 'logout'], timeout=15, **options)
            if result.returncode != 0:
                return 'error'
        code = subprocess.run([*command, 'login', 'status'], timeout=15, **options).returncode
        if code == 0:
            return 'connected'
        if code != 1:
            return 'error'
        if action != 'login':
            return 'signed_out'

        # Codex opens the system browser and handles its own loopback callback.
        self.child = subprocess.Popen([*command, 'login'], **options)
        self.timer = threading.Timer(300, self._expire, (self.child,))
        self.timer.daemon = True
        self.timer.start()
        return 'pending'
