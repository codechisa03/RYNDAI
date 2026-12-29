"""Pydantic-validated structured action schemas."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class ActionType(str, Enum):
    OBSERVE = "observe"
    OPEN_APPLICATION = "open_application"
    FOCUS_WINDOW = "focus_window"
    SWITCH_WINDOW = "switch_window"
    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    MOVE_MOUSE = "move_mouse"
    DRAG_AND_DROP = "drag_and_drop"
    TYPE_TEXT = "type_text"
    PRESS_KEY = "press_key"
    KEYBOARD_SHORTCUT = "keyboard_shortcut"
    SCROLL = "scroll"
    SELECT_TEXT = "select_text"
    COPY = "copy"
    PASTE = "paste"
    READ_VISIBLE_TEXT = "read_visible_text"
    OPEN_URL = "open_url"
    SEARCH_WEB = "search_web"
    CREATE_FILE = "create_file"
    READ_FILE = "read_file"
    EDIT_FILE = "edit_file"
    SAVE_FILE = "save_file"
    CREATE_FOLDER = "create_folder"
    RENAME_FILE = "rename_file"
    MOVE_FILE = "move_file"
    HIGHLIGHT_ELEMENT = "highlight_element"
    DRAW_ANNOTATION = "draw_annotation"
    WAIT_FOR_ELEMENT = "wait_for_element"
    VERIFY_RESULT = "verify_result"
    REQUEST_CONFIRMATION = "request_confirmation"
    ASK_USER = "ask_user"
    COMPLETE_TASK = "complete_task"
    STOP_TASK = "stop_task"


class ActionTarget(BaseModel):
    application: str | None = None
    window_title: str | None = None
    element_id: str | None = None
    element_name: str | None = None
    element_type: str | None = None
    x: int | None = None
    y: int | None = None
    path: str | None = None


class StructuredAction(BaseModel):
    task_id: str
    step_id: str
    observation_id: str = "obs_0"
    action: ActionType
    target: ActionTarget = Field(default_factory=ActionTarget)
    parameters: dict[str, Any] = Field(default_factory=dict)
    expected_result: str = ""
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    timeout_ms: int = Field(default=5000, ge=100, le=120000)
    effect_tag: str | None = None
