from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(slots=True)
class Gate:
    gate_id: str
    gate_type: str
    inputs: list[str]
    output: str
    depth: int


@dataclass(slots=True)
class Netlist:
    inputs: list[str]
    output_name: str
    output_signal: str
    gates: list[Gate]
    signal_depths: dict[str, int]


@dataclass(slots=True)
class ComponentPlacement:
    component_id: str
    component_type: str
    label: str
    signal_name: str
    x: int
    y: int
    layer: int


@dataclass(slots=True)
class WireConnection:
    wire_id: str
    source_component: str
    source_pin: str
    target_component: str
    target_pin: str
    signal_name: str
    route_points: list[tuple[int, int]] = field(default_factory=list)


@dataclass(slots=True)
class BuildPlan:
    expression: str
    output_name: str
    ast: dict
    netlist: Netlist
    placements: list[ComponentPlacement]
    wires: list[WireConnection]
    truth_table: list[dict[str, int]]
    metadata: dict = field(default_factory=dict)

