"""Ephemeral in-memory and auto-cleaning temporary workspace for tasks."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path


class EphemeralScratchWorkspace:
    """Holds temporary task artifacts in memory/tempdir and auto-deletes on completion."""

    def __init__(self, task_id: str) -> None:
        self.task_id = task_id
        self.notes: dict[str, str] = {}
        self.root = Path(tempfile.mkdtemp(prefix=f"ryndai_{task_id}_"))

    def write_temp_file(self, rel_path: str, content: str) -> Path:
        target = (self.root / rel_path).resolve()
        if self.root.resolve() not in target.parents and target != self.root.resolve():
            raise ValueError("Path escapes scratch workspace.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def remember(self, key: str, value: str) -> None:
        self.notes[key] = value

    def cleanup(self) -> None:
        self.notes.clear()
        if self.root.exists():
            shutil.rmtree(self.root, ignore_errors=True)
