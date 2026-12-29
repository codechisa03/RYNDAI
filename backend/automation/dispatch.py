"""Per-task input guard inherited by asynchronous driver calls."""
from contextvars import ContextVar


dispatch_guard = ContextVar("dispatch_guard", default=None)


def check_input():
    guard = dispatch_guard.get()
    if guard is not None and not guard():
        raise PermissionError("Input cancelled")
