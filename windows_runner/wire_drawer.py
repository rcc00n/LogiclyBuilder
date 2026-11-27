from __future__ import annotations

from collections.abc import Mapping

from .anchors import snap_point

DEFAULT_WIRE_GRAB_OFFSET = (-3, 0)
COMPONENT_WIRE_GRAB_OFFSETS = {
    "INPUT": {"out": (-3, 2)},
    "NOT": {"out": (-3, -10)},
}


def draw_wire(
    pyautogui_module,
    start: tuple[int, int],
    end: tuple[int, int],
    route_points: list[tuple[int, int]],
    *,
    grab_offset: tuple[int, int] = DEFAULT_WIRE_GRAB_OFFSET,
    move_duration: float = 0.12,
    segment_pause: float = 0.08,
    start_pause: float = 0.08,
    finish_pause: float = 0.12,
) -> None:
    grab_start = (start[0] + grab_offset[0], start[1] + grab_offset[1])
    pyautogui_module.moveTo(grab_start[0], grab_start[1], duration=move_duration)
    pyautogui_module.sleep(start_pause)
    pyautogui_module.mouseDown()
    pyautogui_module.sleep(segment_pause)
    for point in route_points:
        pyautogui_module.moveTo(point[0], point[1], duration=move_duration)
        pyautogui_module.sleep(segment_pause)
    pyautogui_module.moveTo(end[0], end[1], duration=move_duration)
    pyautogui_module.sleep(segment_pause)
    pyautogui_module.mouseUp()
    pyautogui_module.sleep(finish_pause)


def compute_pin_position(component_xy: tuple[int, int], pin_offset: tuple[int, int], grid_size: int) -> tuple[int, int]:
    return snap_point((component_xy[0] + pin_offset[0], component_xy[1] + pin_offset[1]), grid_size)


def wire_grab_offset_for_pin(config: Mapping[str, object], component_type: str, pin_name: str) -> tuple[int, int]:
    configured_default = _coerce_offset(config.get("wire_grab_default_offset"))
    if configured_default is None:
        configured_default = DEFAULT_WIRE_GRAB_OFFSET

    configured_offsets = config.get("wire_grab_offsets")
    if isinstance(configured_offsets, Mapping):
        component_offsets = configured_offsets.get(component_type)
        if isinstance(component_offsets, Mapping):
            pin_offset = _coerce_offset(component_offsets.get(pin_name))
            if pin_offset is not None:
                return pin_offset

    return COMPONENT_WIRE_GRAB_OFFSETS.get(component_type, {}).get(pin_name, configured_default)


def _coerce_offset(value: object) -> tuple[int, int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        return None
    x, y = value
    if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
        return None
    return int(x), int(y)
