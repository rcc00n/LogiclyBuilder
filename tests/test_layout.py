from pathlib import Path

from shared.layout import LayoutConfig, build_layout
from shared.serializer import build_plan_to_dict, build_plan_from_dict
from shared.synthesize import build_plan_from_expression


def test_layout_has_unique_positions_and_referenced_nodes():
    plan = build_plan_from_expression("OUT=((A&B)|!C)^D")
    positions = {(placement.x, placement.y) for placement in plan.placements}
    assert len(positions) == len(plan.placements)
    placement_ids = {placement.component_id for placement in plan.placements}
    for wire in plan.wires:
        assert wire.source_component in placement_ids
        assert wire.target_component in placement_ids


def test_layout_layers_increase_toward_output():
    plan = build_plan_from_expression("OUT=((A&B)|!C)^D")
    placements = {placement.component_id: placement for placement in plan.placements}
    for wire in plan.wires:
        assert placements[wire.source_component].layer <= placements[wire.target_component].layer


def test_build_plan_round_trip_smoke():
    plan = build_plan_from_expression("RESULT=(IN1&IN2)|(SEL^CLK)")
    clone = build_plan_from_dict(build_plan_to_dict(plan))
    assert clone.expression == plan.expression
    assert len(clone.placements) == len(plan.placements)
    assert len(clone.wires) == len(plan.wires)


def test_large_expression_wraps_within_bounds_without_labels():
    expression = (
        "OUT=(!a&!b&!c&d)|(!a&!b&c&!d)|(!a&b&!c&!d)|(!a&b&c&d)|"
        "(a&!b&!c&d)|(a&!b&c&!d)|(a&b&!c&!d)|(a&b&c&d)"
    )
    layout_config = LayoutConfig(
        grid_size=24,
        row_spacing=3,
        layer_spacing=4,
        max_width_px=1489,
        max_height_px=769,
        manual_input_labels=False,
    )
    plan = build_plan_from_expression(expression, layout_config=layout_config)
    labels = [placement for placement in plan.placements if placement.component_type == "LABEL"]
    assert not labels
    assert len(plan.netlist.gates) == 47
    assert plan.metadata["layers"] == 14
    assert max(placement.x for placement in plan.placements) < layout_config.max_width_px
    assert max(placement.y for placement in plan.placements) < layout_config.max_height_px
