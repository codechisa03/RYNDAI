"""DPI-aware coordinate helpers for overlay annotations and model-point mapping (SC-05, UX-02)."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class CoordinateMapper:
    """All offsets are physical pixels except the explicit DIP origin."""

    monitor: tuple[int, int] = (0, 0)
    dip_origin: tuple[float, float] = (0, 0)
    scale: float = 1.0

    def __post_init__(self):
        if not isfinite(self.scale) or self.scale <= 0:
            raise ValueError("Invalid display scale")

    def from_dip(self, x, y):
        return tuple(m + round((v - d) * self.scale)
                     for v, d, m in zip((x, y), self.dip_origin, self.monitor, strict=True))

    def to_dip(self, x, y):
        return tuple(d + (v - m) / self.scale
                     for v, d, m in zip((x, y), self.dip_origin, self.monitor, strict=True))

    @staticmethod
    def relative(x, y, bounds):
        """Window or canvas bounds in absolute physical desktop pixels."""
        left, top, width, height = bounds
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError("Outside authorized bounds")
        return left + int(x), top + int(y)

    def image(self, x, y, *, size, crop, capture=(0, 0), padding=(0, 0, 0, 0)):
        """Crop is capture-relative. Capture is monitor-relative. Padding is LTRB."""
        left, top, right, bottom = padding
        width, height = size
        cx, cy, cw, ch = crop
        if min(padding) < 0 or min(cw, ch) <= 0:
            raise ValueError("Invalid image geometry")
        if not (left <= x < width - right and top <= y < height - bottom):
            raise ValueError("Point outside image content")
        px = min(cw - 1, round((x - left) * cw / (width - left - right)))
        py = min(ch - 1, round((y - top) * ch / (height - top - bottom)))
        return (self.monitor[0] + capture[0] + cx + px,
                self.monitor[1] + capture[1] + cy + py)



def scale_rect(x: int, y: int, width: int, height: int, dpi_scale: float) -> tuple[int, int, int, int]:
    if dpi_scale <= 0:
        return (x, y, width, height)
    return (
        int(round(x / dpi_scale)),
        int(round(y / dpi_scale)),
        int(round(width / dpi_scale)),
        int(round(height / dpi_scale)),
    )


def map_model_point(
    x: float,
    y: float,
    *,
    model_width: int,
    model_height: int,
    crop_width: int,
    crop_height: int,
    crop_origin_x: int = 0,
    crop_origin_y: int = 0,
    pad_left: int = 0,
    pad_top: int = 0,
) -> tuple[int, int]:
    """Convert model coordinates back through padding, resize, crop, and signed monitor origin."""
    if model_width <= 0 or model_height <= 0:
        raise ValueError("Model dimensions must be positive")
    return CoordinateMapper().image(
        x, y, size=(model_width, model_height),
        crop=(crop_origin_x, crop_origin_y, crop_width, crop_height),
        padding=(pad_left, pad_top, pad_left, pad_top),
    )
