from __future__ import annotations

from pathlib import Path

from .anchors import capture_point, get_foreground_window_title, point_to_list
from .config_loader import load_config, save_config


COMPONENT_PINS = {
    "INPUT": ["out"],
    "OUTPUT": ["in"],
    "AND": ["in1", "in2", "out"],
    "OR": ["in1", "in2", "out"],
    "NOT": ["in", "out"],
    "XOR": ["in1", "in2", "out"],
}

PALETTE_COMPONENT_ORDER = ["INPUT", "OUTPUT", "AND", "OR", "NOT", "XOR"]
WIRE_SOURCE_PINS = {
    "INPUT": {"out"},
    "AND": {"out"},
    "OR": {"out"},
    "NOT": {"out"},
    "XOR": {"out"},
}


def run_calibration(config_path: str | Path, *, mode: str = "quick") -> Path:
    mode = mode.strip().lower()
    if mode not in {"quick", "advanced"}:
        raise ValueError("Calibration mode must be 'quick' or 'advanced'")

    config = load_config(config_path)
    _capture_common_settings(config)
    _capture_quick_points(config)
    if mode == "advanced":
        _capture_advanced_points(config)
    config["calibration_mode"] = mode
    config["calibrated"] = True
    config["component_source_mode"] = "palette"
    config["single_document_mode"] = True

    enable_labels = input("Enable component labels by double-clicking and typing text? [y/N]: ").strip().lower()
    config["enable_component_labels"] = enable_labels == "y"
    config["manual_input_labels"] = False

    output_path = save_config(config, config_path)
    print(f"Saved {mode} calibration to {output_path}")
    return output_path


def _capture_common_settings(config: dict) -> None:
    print("Bring Logicly to the front before continuing.")
    input("Press Enter when Logicly is focused...")
    detected_title = get_foreground_window_title() or ""
    if "logicly" in detected_title.lower():
        config["logicly_window_title"] = detected_title
    else:
        config.setdefault("logicly_window_title", "Logicly")

    exe_path = input(f"Logicly executable path [{config.get('logicly_executable', '')}]: ").strip()
    if exe_path:
        config["logicly_executable"] = exe_path

    use_current_canvas = input(
        f"Use the already opened Logicly canvas without reopening files? [{'Y' if config.get('use_current_canvas', True) else 'N'}]: "
    ).strip().lower()
    if use_current_canvas:
        config["use_current_canvas"] = use_current_canvas == "y"
    else:
        config["use_current_canvas"] = bool(config.get("use_current_canvas", True))

    template_path = input(
        "Starter/template Logicly file path used when creating a new output file "
        f"[{config.get('template_project_path', '')}]: "
    ).strip()
    if template_path:
        config["template_project_path"] = template_path

    grid_size = input(f"Grid size in pixels [{config.get('grid_size', 24)}]: ").strip()
    if grid_size:
        config["grid_size"] = int(grid_size)


def _capture_quick_points(config: dict) -> None:
    print("Quick calibration: capture the canvas, build area, selection tool, and palette points.")
    top_left = capture_point("Hover the mouse over the top-left corner of the Logicly canvas.")
    bottom_right = capture_point("Hover the mouse over the bottom-right corner of the Logicly canvas.")
    config["canvas_bounds"] = [top_left.x, top_left.y, bottom_right.x - top_left.x, bottom_right.y - top_left.y]

    build_origin = capture_point("Hover over the top-left anchor point of the empty build area inside the Logicly document.")
    config["build_origin"] = point_to_list(build_origin)

    selection_tool = capture_point("Hover over the Arrow / Selection tool button.")
    config["selection_tool_point"] = point_to_list(selection_tool)

    palette_scroll_point = capture_point("Hover over a safe point inside the left palette where scrolling to the top should happen.")
    config["palette_scroll_point"] = point_to_list(palette_scroll_point)

    print("Scroll the left palette so INPUT, OUTPUT, AND, OR, NOT, and XOR are all visible.")
    palette_points: dict[str, list[int]] = dict(config.get("palette_points", {}))
    for component in PALETTE_COMPONENT_ORDER:
        point = capture_point(f"Hover over the draggable palette item for {component}.")
        palette_points[component] = point_to_list(point)
    config["palette_points"] = palette_points


def _capture_advanced_points(config: dict) -> None:
    print(
        "Advanced calibration: place one visible sample of each supported component on the canvas. "
        "These samples are used only for pin offsets and optional fallback copy workflows."
    )
    pin_offsets: dict[str, dict[str, list[int]]] = dict(config.get("pin_offsets", {}))
    wire_grab_offsets: dict[str, dict[str, list[int]]] = dict(config.get("wire_grab_offsets", {}))
    sample_centers: dict[str, list[int]] = dict(config.get("component_samples", {}))
    part_bank_locations: dict[str, list[int]] = dict(config.get("part_bank", {}))

    for component, pins in COMPONENT_PINS.items():
        center = capture_point(f"Hover over the center of a visible {component} sample component.")
        sample_centers[component] = point_to_list(center)
        part_bank_locations[component] = point_to_list(center)
        pin_offsets[component] = {}
        wire_grab_offsets[component] = dict(wire_grab_offsets.get(component, {}))
        for pin in pins:
            pin_point = capture_point(f"Hover over the {component} pin '{pin}'.")
            pin_offsets[component][pin] = [pin_point.x - center.x, pin_point.y - center.y]
            if pin in WIRE_SOURCE_PINS.get(component, set()):
                grab_point = capture_point(
                    f"Hover over the point where Logicly reliably grabs a wire from {component} pin '{pin}'."
                )
                wire_grab_offsets[component][pin] = [grab_point.x - pin_point.x, grab_point.y - pin_point.y]

    config["component_samples"] = sample_centers
    config["part_bank"] = part_bank_locations
    config["pin_offsets"] = pin_offsets
    config["wire_grab_offsets"] = wire_grab_offsets
