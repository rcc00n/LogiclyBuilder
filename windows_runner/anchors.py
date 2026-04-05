from __future__ import annotations

import ctypes
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Point:
    x: int
    y: int


def capture_point(prompt: str) -> Point:
    import pyautogui

    input(f"{prompt}\nPress Enter when the mouse is in place...")
    x, y = pyautogui.position()
    return Point(int(x), int(y))


def get_foreground_window_title() -> str:
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def snap_point(point: tuple[int, int], grid_size: int) -> tuple[int, int]:
    return (
        round(point[0] / grid_size) * grid_size,
        round(point[1] / grid_size) * grid_size,
    )


def point_to_list(point: Point) -> list[int]:
    return [point.x, point.y]

