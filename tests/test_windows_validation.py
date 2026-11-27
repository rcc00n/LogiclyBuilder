from copy import deepcopy

import pytest

from shared.synthesize import build_plan_from_expression
from windows_runner.validation import validate_build_requirements


def quick_config() -> dict:
    return {
        "calibrated": True,
        "single_document_mode": True,
        "component_source_mode": "palette",
        "canvas_bounds": [10, 20, 1280, 720],
        "build_origin": [600, 180],
        "palette_points": {
            "INPUT": [50, 100],
            "OUTPUT": [50, 160],
            "AND": [50, 220],
            "OR": [50, 280],
            "NOT": [50, 340],
            "XOR": [50, 400],
        },
    }


def test_quick_config_is_enough_for_palette_placement_only() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    validate_build_requirements(quick_config(), plan, placement_only=True)


def test_build_rejects_uncalibrated_config() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    config = quick_config()
    config["calibrated"] = False
    with pytest.raises(ValueError, match="not been calibrated"):
        validate_build_requirements(config, plan, placement_only=True)


def test_quick_config_rejects_wire_build_without_pin_offsets() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    with pytest.raises(ValueError, match="pin_offsets"):
        validate_build_requirements(quick_config(), plan, placement_only=False)


def test_copy_mode_requires_part_bank_samples() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    config = quick_config()
    config["component_source_mode"] = "parts_bank"
    with pytest.raises(ValueError, match="part_bank"):
        validate_build_requirements(config, plan, placement_only=True)


def test_wire_build_accepts_advanced_pin_offsets() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    config = deepcopy(quick_config())
    config["pin_offsets"] = {
        "INPUT": {"out": [20, 0]},
        "OUTPUT": {"in": [-20, 0]},
        "AND": {"in1": [-24, -12], "in2": [-24, 12], "out": [24, 0]},
    }
    validate_build_requirements(config, plan, placement_only=False)


def test_existing_part_bank_config_counts_as_calibrated() -> None:
    plan = build_plan_from_expression("OUT=A&B")
    config = {
        "single_document_mode": True,
        "canvas_bounds": [275, 112, 1596, 890],
        "build_origin": [738, 142],
        "part_bank": {
            "INPUT": [388, 189],
            "OUTPUT": [413, 339],
            "AND": [419, 528],
        },
    }
    validate_build_requirements(config, plan, placement_only=True)
