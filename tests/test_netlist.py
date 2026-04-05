from shared.netlist import topological_order
from shared.parser import parse_expression
from shared.synthesize import build_plan_from_expression, synthesize_assignment


def test_netlist_gate_types_and_topology():
    assignment = parse_expression("OUT=((A&B)|!C)^D")
    netlist = synthesize_assignment(assignment)
    assert [gate.gate_type for gate in netlist.gates] == ["AND", "NOT", "OR", "XOR"]
    assert topological_order(netlist) == ["n1", "n2", "n3", "n4"]


def test_build_plan_contains_serializable_sections():
    plan = build_plan_from_expression("OUT=((A&B)|!C)^D")
    assert plan.output_name == "OUT"
    assert plan.placements
    assert plan.wires
    assert "gate_count" in plan.metadata

