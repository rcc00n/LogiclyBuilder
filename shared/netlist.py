from __future__ import annotations

from .models import Netlist


def topological_order(netlist: Netlist) -> list[str]:
    return [gate.gate_id for gate in sorted(netlist.gates, key=lambda gate: (gate.depth, gate.gate_id))]


def evaluate_netlist(netlist: Netlist, context: dict[str, int]) -> int:
    signals = {name: 1 if context[name] else 0 for name in netlist.inputs}
    for gate in sorted(netlist.gates, key=lambda item: (item.depth, item.gate_id)):
        values = [signals[input_name] for input_name in gate.inputs]
        if gate.gate_type == "AND":
            signals[gate.output] = 1 if all(values) else 0
        elif gate.gate_type == "OR":
            signals[gate.output] = 1 if any(values) else 0
        elif gate.gate_type == "XOR":
            result = 0
            for value in values:
                result ^= value
            signals[gate.output] = result
        elif gate.gate_type == "NOT":
            signals[gate.output] = 0 if values[0] else 1
        else:
            raise ValueError(f"Unsupported gate type {gate.gate_type}")
    return signals[netlist.output_signal]

