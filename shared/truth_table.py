from __future__ import annotations

from itertools import product

from .ast_nodes import Assignment
from .models import Netlist
from .netlist import evaluate_netlist


def generate_truth_table(assignment: Assignment) -> list[dict[str, int]]:
    rows: list[dict[str, int]] = []
    variables = assignment.variables()
    for values in product([0, 1], repeat=len(variables)):
        context = dict(zip(variables, values))
        rows.append({**context, assignment.output_name: assignment.evaluate(context)})
    return rows


def compare_ast_and_netlist(assignment: Assignment, netlist: Netlist) -> list[dict[str, int]]:
    rows: list[dict[str, int]] = []
    variables = assignment.variables()
    for values in product([0, 1], repeat=len(variables)):
        context = dict(zip(variables, values))
        ast_value = assignment.evaluate(context)
        netlist_value = evaluate_netlist(netlist, context)
        rows.append(
            {
                **context,
                f"{assignment.output_name}_ast": ast_value,
                f"{assignment.output_name}_netlist": netlist_value,
            }
        )
    return rows

