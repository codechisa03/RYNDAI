"""Simultaneous multi-cursor drawing planner for the RYNDAI transparent overlay."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CursorStroke(BaseModel):
    cursor_id: str
    part: str
    color: str = "#38BDF8"
    points: list[list[int]] = Field(default_factory=list)


class MultiCursorDrawing(BaseModel):
    subject: str
    strokes: list[CursorStroke]


def plan_multi_cursor_drawing(subject: str, center_x: int = 640, center_y: int = 400) -> MultiCursorDrawing:
    """Decompose a drawing request into parallel multi-cursor strokes."""
    lower = subject.strip().lower()
    if "elephant" in lower or "யானை" in subject:
        return MultiCursorDrawing(
            subject="elephant",
            strokes=[
                CursorStroke(
                    cursor_id="cursor_head",
                    part="head_and_trunk",
                    color="#38BDF8",
                    points=[
                        [center_x - 80, center_y - 40],
                        [center_x - 130, center_y - 60],
                        [center_x - 160, center_y - 10],
                        [center_x - 150, center_y + 70],
                        [center_x - 125, center_y + 90],
                        [center_x - 115, center_y + 30],
                        [center_x - 80, center_y + 20],
                    ],
                ),
                CursorStroke(
                    cursor_id="cursor_body",
                    part="body_and_legs",
                    color="#60A5FA",
                    points=[
                        [center_x - 80, center_y - 40],
                        [center_x + 40, center_y - 50],
                        [center_x + 90, center_y - 10],
                        [center_x + 85, center_y + 90],
                        [center_x + 55, center_y + 90],
                        [center_x + 55, center_y + 35],
                        [center_x - 45, center_y + 35],
                        [center_x - 45, center_y + 90],
                        [center_x - 75, center_y + 90],
                        [center_x - 80, center_y + 20],
                    ],
                ),
                CursorStroke(
                    cursor_id="cursor_tail",
                    part="tail",
                    color="#22D3EE",
                    points=[
                        [center_x + 90, center_y - 10],
                        [center_x + 125, center_y + 25],
                        [center_x + 130, center_y + 55],
                    ],
                ),
            ],
        )

    return MultiCursorDrawing(
        subject=subject,
        strokes=[
            CursorStroke(
                cursor_id="cursor_1",
                part="primary_shape",
                color="#38BDF8",
                points=[
                    [center_x - 80, center_y - 60],
                    [center_x + 80, center_y - 60],
                    [center_x + 80, center_y + 60],
                    [center_x - 80, center_y + 60],
                    [center_x - 80, center_y - 60],
                ],
            ),
            CursorStroke(
                cursor_id="cursor_2",
                part="accent_detail",
                color="#22D3EE",
                points=[
                    [center_x - 40, center_y],
                    [center_x, center_y - 40],
                    [center_x + 40, center_y],
                    [center_x, center_y + 40],
                    [center_x - 40, center_y],
                ],
            ),
        ],
    )
