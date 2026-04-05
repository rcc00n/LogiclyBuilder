from __future__ import annotations

from .anchors import snap_point


def draw_wire(pyautogui_module, start: tuple[int, int], end: tuple[int, int], route_points: list[tuple[int, int]]) -> None:
    pyautogui_module.moveTo(start[0], start[1], duration=0.05)
    pyautogui_module.mouseDown()
    pyautogui_module.moveTo(end[0], end[1], duration=0.05)
    pyautogui_module.mouseUp()


def compute_pin_position(component_xy: tuple[int, int], pin_offset: tuple[int, int], grid_size: int) -> tuple[int, int]:
    return snap_point((component_xy[0] + pin_offset[0], component_xy[1] + pin_offset[1]), grid_size)
