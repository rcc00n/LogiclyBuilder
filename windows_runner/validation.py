from __future__ import annotations

from shared.models import BuildPlan


def validate_build_requirements(config: dict, plan: BuildPlan, *, placement_only: bool) -> None:
    errors: list[str] = []
    component_source_mode = str(config.get("component_source_mode", "palette")).strip().lower() or "palette"
    used_component_types = sorted({placement.component_type for placement in plan.placements})
    placements_by_id = {placement.component_id: placement for placement in plan.placements}

    if "calibrated" in config:
        if not bool(config.get("calibrated")):
            errors.append("config has not been calibrated yet")
    elif not _looks_calibrated(config):
        errors.append("config has not been calibrated yet")
    if not _has_int_list(config.get("canvas_bounds"), expected_length=4):
        errors.append("missing `canvas_bounds` [left, top, width, height]")
    if bool(config.get("single_document_mode", True)) and not _has_int_list(config.get("build_origin"), expected_length=2):
        errors.append("missing `build_origin` [x, y] for single-document placement")

    if component_source_mode == "palette":
        palette_points = config.get("palette_points", {})
        missing_palette_points = [
            component_type
            for component_type in used_component_types
            if not _has_int_list(palette_points.get(component_type), expected_length=2)
            and component_type not in _built_in_palette_components()
        ]
        if missing_palette_points:
            errors.append(
                "missing `palette_points` for: " + ", ".join(missing_palette_points)
            )
    else:
        part_bank = config.get("part_bank", {})
        missing_part_bank = [
            component_type
            for component_type in used_component_types
            if component_type != "LABEL" and not _has_int_list(part_bank.get(component_type), expected_length=2)
        ]
        if missing_part_bank:
            errors.append(
                "missing `part_bank` sample centers for: " + ", ".join(missing_part_bank)
            )

    if not placement_only:
        pin_offsets = config.get("pin_offsets", {})
        missing_pins: set[str] = set()
        for wire in plan.wires:
            source = placements_by_id[wire.source_component]
            target = placements_by_id[wire.target_component]
            if not _has_int_list(pin_offsets.get(source.component_type, {}).get(wire.source_pin), expected_length=2):
                missing_pins.add(f"{source.component_type}.{wire.source_pin}")
            if not _has_int_list(pin_offsets.get(target.component_type, {}).get(wire.target_pin), expected_length=2):
                missing_pins.add(f"{target.component_type}.{wire.target_pin}")
        if missing_pins:
            errors.append(
                "missing `pin_offsets` for: " + ", ".join(sorted(missing_pins))
            )

    if errors:
        details = "\n".join(f"- {error}" for error in errors)
        raise ValueError(
            "Calibration config is incomplete for this build mode.\n"
            f"{details}\n"
            "Run Quick Calibrate for palette placement, and Advanced Calibrate before enabling wire drawing."
        )


def _has_int_list(value: object, *, expected_length: int) -> bool:
    if not isinstance(value, list) or len(value) < expected_length:
        return False
    return all(isinstance(item, int) for item in value[:expected_length])


def _looks_calibrated(config: dict) -> bool:
    has_canvas = _has_int_list(config.get("canvas_bounds"), expected_length=4)
    has_origin = _has_int_list(config.get("build_origin"), expected_length=2)
    has_palette = isinstance(config.get("palette_points"), dict)
    has_part_bank = isinstance(config.get("part_bank"), dict) and bool(config.get("part_bank"))
    return has_canvas and has_origin and (has_palette or has_part_bank)


def _built_in_palette_components() -> set[str]:
    return {"INPUT", "OUTPUT", "AND", "OR", "NOT", "XOR", "LABEL"}
