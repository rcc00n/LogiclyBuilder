from __future__ import annotations

from pathlib import Path

from .anchors import capture_point, get_foreground_window_title, point_to_list
from .config_loader import load_config, save_config


COMPONENTS = {
    "AND": ["in1", "in2", "out"],
    "OR": ["in1", "in2", "out"],
    "NOT": ["in", "out"],
    "XOR": ["in1", "in2", "out"],
    "INPUT": ["out"],
    "OUTPUT": ["in"],
}


def run_calibration(config_path: str | Path) -> Path:
    import pyautogui

    pyautogui.FAILSAFE = True
    config = load_config(config_path)
    single_document_mode = bool(config.get("single_document_mode", True))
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
    template_prompt_key = "template_project_path" if single_document_mode else "parts_bank_path"
    template_prompt_label = "Single template Logicly file path" if single_document_mode else "Parts bank Logicly file path"
    template_path = input(f"{template_prompt_label} [{config.get(template_prompt_key, '')}]: ").strip()
    if template_path:
        config[template_prompt_key] = template_path
    elif template_prompt_key == "template_project_path" and config.get("parts_bank_path"):
        config["template_project_path"] = config["parts_bank_path"]
    if not single_document_mode:
        blank_project = input(f"Blank project file path [{config.get('blank_project_path', '')}]: ").strip()
        if blank_project:
            config["blank_project_path"] = blank_project
    grid_size = input(f"Grid size in pixels [{config.get('grid_size', 24)}]: ").strip()
    if grid_size:
        config["grid_size"] = int(grid_size)

    top_left = capture_point("Hover the mouse over the top-left corner of the Logicly canvas.")
    bottom_right = capture_point("Hover the mouse over the bottom-right corner of the Logicly canvas.")
    config["canvas_bounds"] = [top_left.x, top_left.y, bottom_right.x - top_left.x, bottom_right.y - top_left.y]

    if single_document_mode:
        build_origin = capture_point(
            "Hover over the top-left anchor point of the empty build area inside the same Logicly document."
        )
        config["build_origin"] = point_to_list(build_origin)
    else:
        parts_bank_switch = capture_point("Activate the parts bank document and hover over the click target used to switch back to it.")
        target_switch = capture_point("Activate the target document and hover over the click target used to switch to it.")
        config.setdefault("document_switch", {})
        config["document_switch"]["parts_bank"] = point_to_list(parts_bank_switch)
        config["document_switch"]["target"] = point_to_list(target_switch)

    pin_offsets: dict[str, dict[str, list[int]]] = {}
    part_bank_locations: dict[str, list[int]] = {}
    print("Open the template document. The prompts will record component centers and pin offsets.")
    for component, pins in COMPONENTS.items():
        center = capture_point(f"Hover over the center of the spare {component} component in the parts bank.")
        part_bank_locations[component] = point_to_list(center)
        pin_offsets[component] = {}
        for pin in pins:
            pin_point = capture_point(f"Hover over the {component} pin '{pin}'.")
            pin_offsets[component][pin] = [pin_point.x - center.x, pin_point.y - center.y]

    config["part_bank"] = part_bank_locations
    config["pin_offsets"] = pin_offsets
    config["single_document_mode"] = single_document_mode

    enable_labels = input("Enable component labels by double-clicking and typing text? [y/N]: ").strip().lower()
    config["enable_component_labels"] = enable_labels == "y"
    output_path = save_config(config, config_path)
    print(f"Saved calibration to {output_path}")
    return output_path
