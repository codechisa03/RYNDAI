import sys
import subprocess
import pytest


@pytest.mark.skipif(sys.platform != "win32", reason="Win32 process context")
def test_backend_starts_per_monitor_v2():
    subprocess.run([sys.executable, "-c", """
import backend.main
import ctypes
user = ctypes.WinDLL("user32")
user.GetThreadDpiAwarenessContext.restype = ctypes.c_void_p
user.AreDpiAwarenessContextsEqual.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
assert user.AreDpiAwarenessContextsEqual(user.GetThreadDpiAwarenessContext(), -4)
"""], check=True)
