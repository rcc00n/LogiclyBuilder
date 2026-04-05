from __future__ import annotations

from dataclasses import dataclass

from .models import ComponentPlacement, Netlist, WireConnection


@dataclass(frozen=True, slots=True)
class LayoutConfig:
    grid_size: int = 24
    layer_spacing: int = 8
    row_spacing: int = 5
    margin_x: int = 2
    margin_y: int = 2


def build_layout(
    netlist: Netlist,
    *,
    layout_config: LayoutConfig | None = None,
) -> tuple[list[ComponentPlacement], list[WireConnection]]:
    config = layout_config or LayoutConfig()
    placements: list[ComponentPlacement] = []
    placement_by_signal: dict[str, ComponentPlacement] = {}
    used_rows_by_layer: dict[int, set[int]] = {}

    def reserve_row(layer: int, desired_row: int) -> int:
        rows = used_rows_by_layer.setdefault(layer, set())
        row = desired_row
        while row in rows:
            row += 1
        rows.add(row)
        return row

    def coords_for(layer: int, row: int) -> tuple[int, int]:
        return (
            (config.margin_x + layer * config.layer_spacing) * config.grid_size,
            (config.margin_y + row * config.row_spacing) * config.grid_size,
        )

    for row_index, name in enumerate(netlist.inputs):
        row = reserve_row(0, row_index)
        x, y = coords_for(0, row)
        placement = ComponentPlacement(
            component_id=f"INPUT:{name}",
            component_type="INPUT",
            label=name,
            signal_name=name,
            x=x,
            y=y,
            layer=0,
        )
        placements.append(placement)
        placement_by_signal[name] = placement

    gates_by_depth: dict[int, list] = {}
    for gate in netlist.gates:
        gates_by_depth.setdefault(gate.depth, []).append(gate)

    for depth in sorted(gates_by_depth):
        layer = depth
        ordered_gates = []
        for gate in gates_by_depth[depth]:
            source_rows = [placement_by_signal[input_signal].y for input_signal in gate.inputs]
            average_y = sum(source_rows) / len(source_rows)
            ordered_gates.append((average_y, gate))
        ordered_gates.sort(key=lambda item: (item[0], item[1].gate_id))
        for average_y, gate in ordered_gates:
            desired_row = int(round((average_y / config.grid_size - config.margin_y) / config.row_spacing))
            row = reserve_row(layer, max(desired_row, 0))
            x, y = coords_for(layer, row)
            placement = ComponentPlacement(
                component_id=f"GATE:{gate.gate_id}",
                component_type=gate.gate_type,
                label=gate.gate_id,
                signal_name=gate.output,
                x=x,
                y=y,
                layer=layer,
            )
            placements.append(placement)
            placement_by_signal[gate.output] = placement

    output_layer = max((placement.layer for placement in placements), default=0) + 1
    output_source = placement_by_signal[netlist.output_signal]
    output_row_guess = int(round((output_source.y / config.grid_size - config.margin_y) / config.row_spacing))
    output_row = reserve_row(output_layer, max(output_row_guess, 0))
    output_x, output_y = coords_for(output_layer, output_row)
    output_placement = ComponentPlacement(
        component_id=f"OUTPUT:{netlist.output_name}",
        component_type="OUTPUT",
        label=netlist.output_name,
        signal_name=netlist.output_name,
        x=output_x,
        y=output_y,
        layer=output_layer,
    )
    placements.append(output_placement)

    wires: list[WireConnection] = []
    for gate in netlist.gates:
        target = placement_by_signal[gate.output]
        pin_names = ["in"] if len(gate.inputs) == 1 else [f"in{index + 1}" for index in range(len(gate.inputs))]
        for signal_name, pin_name in zip(gate.inputs, pin_names):
            source = placement_by_signal[signal_name]
            bend_x = _snap(((source.x + target.x) // 2), config.grid_size)
            wires.append(
                WireConnection(
                    wire_id=f"{signal_name}->{gate.output}:{pin_name}",
                    source_component=source.component_id,
                    source_pin="out",
                    target_component=target.component_id,
                    target_pin=pin_name,
                    signal_name=signal_name,
                    route_points=[(bend_x, source.y), (bend_x, target.y)],
                )
            )
    bend_x = _snap(((output_source.x + output_placement.x) // 2), config.grid_size)
    wires.append(
        WireConnection(
            wire_id=f"{netlist.output_signal}->{netlist.output_name}:in",
            source_component=output_source.component_id,
            source_pin="out",
            target_component=output_placement.component_id,
            target_pin="in",
            signal_name=netlist.output_signal,
            route_points=[(bend_x, output_source.y), (bend_x, output_placement.y)],
        )
    )
    placements.sort(key=lambda item: (item.layer, item.y, item.x, item.component_id))
    return placements, wires


def _snap(value: int, grid: int) -> int:
    return round(value / grid) * grid
