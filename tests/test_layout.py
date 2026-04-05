from pathlib import Path

from shared.layout import build_layout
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
