"""TDD unit tests for screen capture error classification, fallback chain, and retry cap."""

from __future__ import annotations

import uuid
from pathlib import Path

import httpx
import pytest
from PIL import Image

from backend.config import Settings
from backend.main import create_app
from backend.vision.diagnostics import (
    CaptureErrorCode,
    CaptureErrorInfo,
    ResilientCaptureManager,
    classify_capture_exception,
    get_error_catalog,
)


def test_all_error_reasons_have_english_tamil_and_next_action() -> None:
    catalog = get_error_catalog()
    expected = {
        CaptureErrorCode.NO_SOURCE,
        CaptureErrorCode.PERMISSION_DENIED,
        CaptureErrorCode.SOURCE_LOST,
        CaptureErrorCode.BACKEND_FAILED,
        CaptureErrorCode.FRAME_TIMEOUT,
        CaptureErrorCode.ELEVATED_TARGET,
        CaptureErrorCode.PROTECTED_CONTENT,
        CaptureErrorCode.SCREEN_LOCKED,
        CaptureErrorCode.NO_VISION_MODEL,
        CaptureErrorCode.PROVIDER_REJECTED,
    }
    assert set(catalog.keys()) == expected
    for code, info in catalog.items():
        assert info.reason == code
        assert len(info.message_en) > 10
        assert len(info.message_ta) > 5
        assert len(info.next_action_en) > 5
        assert len(info.next_action_ta) > 5


def test_classify_provider_and_os_exceptions() -> None:
    assert classify_capture_exception(PermissionError("access denied")).reason == CaptureErrorCode.PERMISSION_DENIED
    assert classify_capture_exception(TimeoutError("frame timed out")).reason == CaptureErrorCode.FRAME_TIMEOUT
    assert classify_capture_exception(PermissionError("elevated admin target")).reason == CaptureErrorCode.ELEVATED_TARGET
    assert classify_capture_exception(RuntimeError("No vision support for model")).reason == CaptureErrorCode.NO_VISION_MODEL
    assert classify_capture_exception(ValueError("Provider rejected payload 413")).reason == CaptureErrorCode.PROVIDER_REJECTED
    assert classify_capture_exception(RuntimeError("Display disconnected")).reason == CaptureErrorCode.SOURCE_LOST


@pytest.mark.asyncio
async def test_fallback_chain_recovers_when_first_backend_fails() -> None:
    calls: list[str] = []

    def fail_dxcam():
        calls.append("dxcam")
        raise RuntimeError("DXGI unavailable")

    def ok_imagegrab():
        calls.append("imagegrab")
        return Image.new("RGB", (64, 64), color=(10, 20, 30))

    mgr = ResilientCaptureManager(
        backends=[("dxcam", fail_dxcam), ("imagegrab", ok_imagegrab)],
        max_retries=3,
        backoff_s=0.0,
    )
    img, backend_used = await mgr.capture_with_fallback()
    assert backend_used == "imagegrab"
    assert img.size == (64, 64)
    assert calls == ["dxcam", "imagegrab"]


@pytest.mark.asyncio
async def test_retry_cap_stops_after_3_attempts() -> None:
    attempts = 0

    def always_fail():
        nonlocal attempts
        attempts += 1
        raise TimeoutError("Capture timed out")

    mgr = ResilientCaptureManager(
        backends=[("wgc", always_fail)],
        max_retries=3,
        backoff_s=0.0,
    )
    with pytest.raises(CaptureErrorInfo) as exc_info:
        await mgr.capture_with_fallback()
    assert attempts == 3
    assert exc_info.value.reason == CaptureErrorCode.FRAME_TIMEOUT


def test_source_reselection_after_monitor_change() -> None:
    mgr = ResilientCaptureManager(backends=[], max_retries=3, backoff_s=0.0)
    mgr.selected_monitor_id = "monitor_2"
    changed = mgr.reconcile_monitors(["monitor_1"])
    assert changed is True
    # Losing a grant requires the user to choose again.
    assert mgr.selected_monitor_id is None
