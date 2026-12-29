"""Workspace-scoped file operations with restricted-path protection."""

from __future__ import annotations

import shutil
from pathlib import Path

from backend.security.permissions import PermissionConfig


class FileManager:
    """Performs safe file and folder operations within approved paths."""

    def __init__(self, permissions: PermissionConfig) -> None:
        self.permissions = permissions

    def _validate(self, path_str: str) -> Path:
        if self.permissions.is_path_restricted(path_str):
            raise PermissionError(f"Access denied to restricted path: {path_str}")
        return Path(path_str).resolve()

    def create_folder(self, path_str: str) -> dict[str, object]:
        p = self._validate(path_str)
        p.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "path": str(p)}

    def create_file(self, path_str: str, content: str = "") -> dict[str, object]:
        p = self._validate(path_str)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(p)}

    def read_file(self, path_str: str) -> dict[str, object]:
        p = self._validate(path_str)
        return {"ok": True, "path": str(p), "content": p.read_text(encoding="utf-8")}

    def edit_file(self, path_str: str, content: str) -> dict[str, object]:
        p = self._validate(path_str)
        p.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(p)}

    def rename_file(self, src: str, dst: str) -> dict[str, object]:
        s = self._validate(src)
        d = self._validate(dst)
        s.rename(d)
        return {"ok": True, "path": str(d)}

    def move_file(self, src: str, dst: str) -> dict[str, object]:
        s = self._validate(src)
        d = self._validate(dst)
        shutil.move(str(s), str(d))
        return {"ok": True, "path": str(d)}
