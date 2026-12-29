"""Screen annotation models and teaching-mode manager."""

from __future__ import annotations

import uuid
from enum import Enum
from pydantic import BaseModel, Field


class AnnotationKind(str, Enum):
    HIGHLIGHT = "highlight"
    CIRCLE = "circle"
    RECTANGLE = "rectangle"
    ARROW = "arrow"
    LINE = "line"
    LABEL = "label"
    STEP = "step"


class AnnotationItem(BaseModel):
    id: str = Field(default_factory=lambda: f"ann_{uuid.uuid4().hex[:8]}")
    kind: AnnotationKind
    x: int
    y: int
    width: int = 0
    height: int = 0
    label: str = ""
    step_number: int | None = None
    text_color: str = "#FFFFFF"
    bg_color: str = "#2563EB"
    font_size: int = 14
    window_title: str | None = None


class AnnotationManager:
    """Manages active click-through annotations on the overlay."""

    def __init__(self) -> None:
        self._items: dict[str, AnnotationItem] = {}

    def add(self, item: AnnotationItem) -> AnnotationItem:
        self._items[item.id] = item
        return item

    def remove(self, annotation_id: str) -> bool:
        return self._items.pop(annotation_id, None) is not None

    def clear(self) -> None:
        self._items.clear()

    def list_all(self) -> list[AnnotationItem]:
        return list(self._items.values())
