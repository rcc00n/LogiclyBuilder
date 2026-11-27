from __future__ import annotations

from dataclasses import asdict
from itertools import product

from .ast_nodes import Assignment, BinaryExpr, Expr, UnaryExpr, Variable
from .layout import LayoutConfig, build_layout
from .models import BuildPlan, Gate, Netlist
from .netlist import evaluate_netlist
from .parser import parse_expression


class Synthesizer:
    def __init__(self) -> None:
        self.gate_index = 0
        self.gates: list[Gate] = []
        self.signal_depths: dict[str, int] = {}

    def next_signal(self) -> str:
        self.gate_index += 1
        return f"n{self.gate_index}"

    def emit(self, gate_type: str, inputs: list[str], depth: int) -> str:
        signal = self.next_signal()
        self.gates.append(
            Gate(
                gate_id=signal,
                gate_type=gate_type,
                inputs=inputs,
                output=signal,
                depth=depth,
            )
        )
        self.signal_depths[signal] = depth
        return signal

    def synthesize_expr(self, expr: Expr) -> tuple[str, int]:
        if isinstance(expr, Variable):
            self.signal_depths.setdefault(expr.name, 0)
            return expr.name, 0
        if isinstance(expr, UnaryExpr):
            operand_signal, operand_depth = self.synthesize_expr(expr.operand)
            depth = operand_depth + 1
            return self.emit("NOT", [operand_signal], depth), depth
        if isinstance(expr, BinaryExpr):
            left_signal, left_depth = self.synthesize_expr(expr.left)
            right_signal, right_depth = self.synthesize_expr(expr.right)
            depth = max(left_depth, right_depth) + 1
            return self.emit(expr.op, [left_signal, right_signal], depth), depth
        raise TypeError(f"Unsupported expression node {type(expr)!r}")


def synthesize_assignment(assignment: Assignment) -> Netlist:
    synth = Synthesizer()
    output_signal, _ = synth.synthesize_expr(assignment.expression)
    return Netlist(
        inputs=assignment.variables(),
        output_name=assignment.output_name,
        output_signal=output_signal,
        gates=synth.gates,
        signal_depths=synth.signal_depths,
    )


def _truth_table(assignment: Assignment, netlist: Netlist) -> list[dict[str, int]]:
    rows: list[dict[str, int]] = []
    for values in product([0, 1], repeat=len(netlist.inputs)):
        context = dict(zip(netlist.inputs, values))
        ast_value = assignment.evaluate(context)
        netlist_value = evaluate_netlist(netlist, context)
        if ast_value != netlist_value:
            raise AssertionError(
                f"Synthesized netlist mismatch for {context}: ast={ast_value} netlist={netlist_value}"
            )
        rows.append({**context, assignment.output_name: ast_value})
    return rows


def build_plan_from_expression(
    expression: str,
    *,
    layout_config: LayoutConfig | None = None,
) -> BuildPlan:
    assignment = parse_expression(expression)
    netlist = synthesize_assignment(assignment)
    effective_layout = layout_config or LayoutConfig()
    placements, wires = build_layout(netlist, layout_config=effective_layout)
    truth_table = _truth_table(assignment, netlist)
    metadata = {
        "variables": assignment.variables(),
        "gate_count": len(netlist.gates),
        "layers": max((placement.layer for placement in placements), default=0) + 1,
        "grid_size": effective_layout.grid_size,
        "layout_row_spacing": effective_layout.row_spacing,
        "layout_layer_spacing": effective_layout.layer_spacing,
        "layout_max_width_px": effective_layout.max_width_px,
        "layout_max_height_px": effective_layout.max_height_px,
        "manual_input_labels": effective_layout.manual_input_labels,
    }
    return BuildPlan(
        expression=expression,
        output_name=assignment.output_name,
        ast=assignment_to_dict(assignment),
        netlist=netlist,
        placements=placements,
        wires=wires,
        truth_table=truth_table,
        metadata=metadata,
    )


def assignment_to_dict(assignment: Assignment) -> dict:
    return {
        "output_name": assignment.output_name,
        "expression": expr_to_dict(assignment.expression),
    }


def expr_to_dict(expr: Expr) -> dict:
    if isinstance(expr, Variable):
        return {"type": "Variable", "name": expr.name}
    if isinstance(expr, UnaryExpr):
        return {"type": "UnaryExpr", "op": expr.op, "operand": expr_to_dict(expr.operand)}
    if isinstance(expr, BinaryExpr):
        return {
            "type": "BinaryExpr",
            "op": expr.op,
            "left": expr_to_dict(expr.left),
            "right": expr_to_dict(expr.right),
        }
    raise TypeError(f"Unsupported expression node {type(expr)!r}")
