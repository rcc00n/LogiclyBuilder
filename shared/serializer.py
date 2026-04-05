from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .ast_nodes import Assignment, BinaryExpr, UnaryExpr, Variable
from .models import BuildPlan, ComponentPlacement, Gate, Netlist, WireConnection


def save_build_plan(plan: BuildPlan, path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(build_plan_to_dict(plan), indent=2), encoding="utf-8")
    return output_path


def load_build_plan(path: str | Path) -> BuildPlan:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return build_plan_from_dict(data)


def build_plan_to_dict(plan: BuildPlan) -> dict:
    return {
        "expression": plan.expression,
        "output_name": plan.output_name,
        "ast": plan.ast,
        "netlist": {
            "inputs": plan.netlist.inputs,
            "output_name": plan.netlist.output_name,
            "output_signal": plan.netlist.output_signal,
            "signal_depths": plan.netlist.signal_depths,
            "gates": [asdict(gate) for gate in plan.netlist.gates],
        },
        "placements": [asdict(item) for item in plan.placements],
        "wires": [asdict(item) for item in plan.wires],
        "truth_table": plan.truth_table,
        "metadata": plan.metadata,
    }


def build_plan_from_dict(data: dict) -> BuildPlan:
    netlist_data = data["netlist"]
    netlist = Netlist(
        inputs=list(netlist_data["inputs"]),
        output_name=netlist_data["output_name"],
        output_signal=netlist_data["output_signal"],
        gates=[Gate(**gate) for gate in netlist_data["gates"]],
        signal_depths={key: int(value) for key, value in netlist_data["signal_depths"].items()},
    )
    placements = [ComponentPlacement(**placement) for placement in data["placements"]]
    wires = [
        WireConnection(
            wire_id=wire["wire_id"],
            source_component=wire["source_component"],
            source_pin=wire["source_pin"],
            target_component=wire["target_component"],
            target_pin=wire["target_pin"],
            signal_name=wire["signal_name"],
            route_points=[tuple(point) for point in wire.get("route_points", [])],
        )
        for wire in data["wires"]
    ]
    return BuildPlan(
        expression=data["expression"],
        output_name=data["output_name"],
        ast=data["ast"],
        netlist=netlist,
        placements=placements,
        wires=wires,
        truth_table=list(data["truth_table"]),
        metadata=dict(data.get("metadata", {})),
    )


def ast_from_dict(data: dict):
    node_type = data["type"]
    if node_type == "Variable":
        return Variable(data["name"])
    if node_type == "UnaryExpr":
        return UnaryExpr(op=data["op"], operand=ast_from_dict(data["operand"]))
    if node_type == "BinaryExpr":
        return BinaryExpr(
            op=data["op"],
            left=ast_from_dict(data["left"]),
            right=ast_from_dict(data["right"]),
        )
    raise ValueError(f"Unknown AST node type {node_type}")


def assignment_from_dict(data: dict) -> Assignment:
    return Assignment(output_name=data["output_name"], expression=ast_from_dict(data["expression"]))

