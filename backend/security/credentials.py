"""OS credential storage using Windows Credential Manager (advapi32)."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes


class CredentialStore:
    """Stores provider API keys in Windows Credential Manager (or isolated memory in tests)."""

    SERVICE_PREFIX = "RYNDAI:"

    def __init__(self, use_os_store: bool | None = None) -> None:
        self._use_os = (sys.platform == "win32") if use_os_store is None else use_os_store
        self._memory_fallback: dict[str, str] = {}

    def _target(self, ref: str) -> str:
        return f"{self.SERVICE_PREFIX}{ref}"

    def set_secret(self, ref: str, secret: str) -> None:
        if not ref or not secret:
            raise ValueError("Credential ref and secret must be non-empty.")
        if not self._use_os:
            self._memory_fallback[ref] = secret
            return
        self._win_write(self._target(ref), secret)

    def get_secret(self, ref: str) -> str | None:
        if not self._use_os:
            return self._memory_fallback.get(ref)
        return self._win_read(self._target(ref))

    def delete_secret(self, ref: str) -> bool:
        if not self._use_os:
            return self._memory_fallback.pop(ref, None) is not None
        return self._win_delete(self._target(ref))

    def has_secret(self, ref: str) -> bool:
        return self.get_secret(ref) is not None

    @staticmethod
    def _win_write(target: str, secret: str) -> None:
        advapi32 = ctypes.WinDLL("advapi32.dll", use_last_error=True)

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        blob = secret.encode("utf-16-le")
        blob_buf = (ctypes.c_byte * len(blob)).from_buffer_copy(blob)
        cred = CREDENTIALW(
            Flags=0,
            Type=1,  # CRED_TYPE_GENERIC
            TargetName=target,
            Comment="RYNDAI provider credential",
            CredentialBlobSize=len(blob),
            CredentialBlob=blob_buf,
            Persist=2,  # CRED_PERSIST_LOCAL_MACHINE
            AttributeCount=0,
            Attributes=None,
            TargetAlias=None,
            UserName="ryndai",
        )
        ok = advapi32.CredWriteW(ctypes.byref(cred), 0)
        if not ok:
            raise ctypes.WinError(ctypes.get_last_error())

    @staticmethod
    def _win_read(target: str) -> str | None:
        advapi32 = ctypes.WinDLL("advapi32.dll", use_last_error=True)

        class CREDENTIALW(ctypes.Structure):
            _fields_ = [
                ("Flags", wintypes.DWORD),
                ("Type", wintypes.DWORD),
                ("TargetName", wintypes.LPWSTR),
                ("Comment", wintypes.LPWSTR),
                ("LastWritten", wintypes.FILETIME),
                ("CredentialBlobSize", wintypes.DWORD),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
                ("Persist", wintypes.DWORD),
                ("AttributeCount", wintypes.DWORD),
                ("Attributes", ctypes.c_void_p),
                ("TargetAlias", wintypes.LPWSTR),
                ("UserName", wintypes.LPWSTR),
            ]

        p_cred = ctypes.POINTER(CREDENTIALW)()
        ok = advapi32.CredReadW(target, 1, 0, ctypes.byref(p_cred))
        if not ok:
            return None
        try:
            size = p_cred.contents.CredentialBlobSize
            raw = bytes(ctypes.cast(p_cred.contents.CredentialBlob, ctypes.POINTER(ctypes.c_ubyte * size)).contents)
            return raw.decode("utf-16-le")
        finally:
            advapi32.CredFree(p_cred)

    @staticmethod
    def _win_delete(target: str) -> bool:
        advapi32 = ctypes.WinDLL("advapi32.dll", use_last_error=True)
        return bool(advapi32.CredDeleteW(target, 1, 0))
