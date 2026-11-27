from __future__ import annotations

from dataclasses import dataclass

from .models import ComponentPlacement, Netlist, WireConnection


_COMPONENT_HALF_SIZES: dict[str, tuple[int, int]] = {
    "INPUT": (60, 50),
    "OUTPUT": (45, 70),
    "AND": (55, 38),
    "OR": (55, 38),
    "XOR": (60, 42),
    "NOT": (50, 34),
    "LABEL": (108, 18),
}

_TARGET_LABEL_OFFSETS: dict[str, tuple[int, int]] = {
    "in": (-2, 0),
    "in1": (-2, -1),
    "in2": (-2, 1),
}


@dataclass(frozen=True, slots=True)
class LayoutConfig:
    grid_size: int = 24
    layer_spacing: int = 4
    row_spacing: int = 3
    margin_x: int = 1
    margin_y: int = 1
    max_width_px: int | None = None
    max_height_px: int | None = None
    max_rows: int | None = None
    manual_input_labels: bool = False


def build_layout(
    netlist: Netlist,
    *,
    layout_config: LayoutConfig | None = None,
) -> tuple[list[ComponentPlacement], list[WireConnection]]:
    config = layout_config or LayoutConfig()
    max_rows = _resolve_max_rows(config)
    placements: list[ComponentPlacement] = []
    placement_by_signal: dict[str, ComponentPlacement] = {}
    placement_by_id: dict[str, ComponentPlacement] = {}
    row_by_signal: dict[str, int] = {}
    next_column = 0

    input_rows = list(range(len(netlist.inputs)))
    input_columns = _column_count_for_rows(input_rows, max_rows=max_rows)
    for row_index, name in enumerate(netlist.inputs):
        column_offset, row = _column_offset_and_row(row_index, max_rows=max_rows)
        x, y = _coords_for(config, next_column + column_offset, row)
        placement = ComponentPlacement(
            component_id=f"INPUT:{name}",
            component_type="INPUT",
            label=name,
            signal_name=name,
            x=x,
            y=y,
            layer=next_column + column_offset,
        )
        placements.append(placement)
        placement_by_signal[name] = placement
        placement_by_id[placement.component_id] = placement
        row_by_signal[name] = row
    next_column += input_columns

    gates_by_depth: dict[int, list] = {}
    for gate in netlist.gates:
        gates_by_depth.setdefault(gate.depth, []).append(gate)

    for depth in sorted(gates_by_depth):
        group_columns: list[set[int]] = []
        ordered_gates = []
        for gate in gates_by_depth[depth]:
            source_rows = [row_by_signal[input_signal] for input_signal in gate.inputs]
            average_row = sum(source_rows) / len(source_rows)
            ordered_gates.append((average_row, gate))
        ordered_gates.sort(key=lambda item: (item[0], item[1].gate_id))
        for average_row, gate in ordered_gates:
            desired_row = max(int(round(average_row)), 0)
            column_offset, row = _reserve_wrapped_slot(group_columns, desired_row, max_rows=max_rows)
            layer = next_column + column_offset
            x, y = _coords_for(config, layer, row)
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
            placement_by_id[placement.component_id] = placement
            row_by_signal[gate.output] = row
        next_column += max(len(group_columns), 1)

    output_source = placement_by_signal[netlist.output_signal]
    output_row = row_by_signal[netlist.output_signal]
    output_x, output_y = _coords_for(config, next_column, output_row)
    output_placement = ComponentPlacement(
        component_id=f"OUTPUT:{netlist.output_name}",
        component_type="OUTPUT",
        label=netlist.output_name,
        signal_name=netlist.output_name,
        x=output_x,
        y=output_y,
        layer=next_column,
    )
    placements.append(output_placement)
    placement_by_id[output_placement.component_id] = output_placement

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

    if config.manual_input_labels:
        input_labels = _build_input_labels(
            netlist=netlist,
            wires=wires,
            placements_by_id=placement_by_id,
            config=config,
        )
        placements.extend(input_labels)

    _ensure_within_bounds(placements, config)
    placements.sort(key=_placement_sort_key)
    return placements, wires


def _build_input_labels(
    *,
    netlist: Netlist,
    wires: list[WireConnection],
    placements_by_id: dict[str, ComponentPlacement],
    config: LayoutConfig,
) -> list[ComponentPlacement]:
    labels: list[ComponentPlacement] = []
    input_wire_indexes: dict[str, int] = {name: 0 for name in netlist.inputs}

    for input_name in netlist.inputs:
        source = placements_by_id[f"INPUT:{input_name}"]
        x, y = _clamp_label_position(
            source.x + config.grid_size * 2,
            source.y - config.grid_size,
            component_type="LABEL",
            config=config,
        )
        labels.append(
            ComponentPlacement(
                component_id=f"LABEL:INPUT:{input_name}:SRC",
                component_type="LABEL",
                label=input_name,
                signal_name=input_name,
                x=x,
                y=y,
                layer=source.layer,
            )
        )

    for wire in wires:
        if not wire.source_component.startswith("INPUT:"):
            continue
        input_name = wire.signal_name
        input_wire_indexes[input_name] += 1
        suffix = input_wire_indexes[input_name]
        target = placements_by_id[wire.target_component]
        offset_x, offset_y = _TARGET_LABEL_OFFSETS.get(wire.target_pin, (-2, 0))
        x, y = _clamp_label_position(
            target.x + offset_x * config.grid_size,
            target.y + offset_y * config.grid_size,
            component_type="LABEL",
            config=config,
        )
        labels.append(
            ComponentPlacement(
                component_id=f"LABEL:WIRE:{input_name}:{suffix}",
                component_type="LABEL",
                label=f"{input_name}{suffix}:{wire.target_pin}",
                signal_name=input_name,
                x=x,
                y=y,
                layer=max(target.layer - 1, 0),
            )
        )
    output = placements_by_id.get(f"OUTPUT:{netlist.output_name}")
    if output is not None:
        x, y = _clamp_label_position(
            output.x + config.grid_size * 2,
            output.y - config.grid_size,
            component_type="LABEL",
            config=config,
        )
        labels.append(
            ComponentPlacement(
                component_id=f"LABEL:OUTPUT:{netlist.output_name}",
                component_type="LABEL",
                label=netlist.output_name,
                signal_name=netlist.output_name,
                x=x,
                y=y,
                layer=output.layer,
            )
        )
    return labels


def _coords_for(config: LayoutConfig, layer: int, row: int) -> tuple[int, int]:
    return (
        (config.margin_x + layer * config.layer_spacing) * config.grid_size,
        (config.margin_y + row * config.row_spacing) * config.grid_size,
    )


def _column_count_for_rows(rows: list[int], *, max_rows: int | None) -> int:
    if not rows:
        return 1
    if max_rows is None:
        return 1
    return max(1, ((len(rows) - 1) // max_rows) + 1)


def _column_offset_and_row(index: int, *, max_rows: int | None) -> tuple[int, int]:
    if max_rows is None:
        return 0, index
    return index // max_rows, index % max_rows


def _reserve_wrapped_slot(
    columns: list[set[int]],
    desired_row: int,
    *,
    max_rows: int | None,
) -> tuple[int, int]:
    if max_rows is None:
        if not columns:
            columns.append(set())
        rows = columns[0]
        row = desired_row
        while row in rows:
            row += 1
        rows.add(row)
        return 0, row

    if not columns:
        columns.append(set())

    best_column = -1
    best_row = -1
    best_distance = None
    for column_index, used_rows in enumerate(columns):
        if len(used_rows) >= max_rows:
            continue
        candidate_row = _nearest_available_row(desired_row, used_rows, max_rows=max_rows)
        candidate_distance = abs(candidate_row - max(desired_row, 0))
        if best_distance is None or (candidate_distance, column_index, candidate_row) < (
            best_distance,
            best_column,
            best_row,
        ):
            best_distance = candidate_distance
            best_column = column_index
            best_row = candidate_row

    if best_column == -1:
        best_column = len(columns)
        columns.append(set())
        best_row = min(max(desired_row, 0), max_rows - 1)

    columns[best_column].add(best_row)
    return best_column, best_row


def _nearest_available_row(desired_row: int, used_rows: set[int], *, max_rows: int) -> int:
    clamped = min(max(desired_row, 0), max_rows - 1)
    for distance in range(max_rows):
        candidates = []
        lower = clamped - distance
        upper = clamped + distance
        if 0 <= lower < max_rows:
            candidates.append(lower)
        if upper != lower and 0 <= upper < max_rows:
            candidates.append(upper)
        for row in candidates:
            if row not in used_rows:
                return row
    raise ValueError("No rows left in the current column")


def _resolve_max_rows(config: LayoutConfig) -> int | None:
    if config.max_rows is not None:
        return max(config.max_rows, 1)
    if config.max_height_px is None:
        return None
    usable_height = config.max_height_px - (config.margin_y + 2) * config.grid_size
    if usable_height <= 0:
        return 1
    step = max(config.row_spacing, 1) * config.grid_size
    return max(1, 1 + usable_height // step)


def _clamp_label_position(x: int, y: int, *, component_type: str, config: LayoutConfig) -> tuple[int, int]:
    width_limit = config.max_width_px
    height_limit = config.max_height_px
    half_width, half_height = _COMPONENT_HALF_SIZES.get(component_type, (60, 24))
    min_x = config.grid_size
    min_y = config.grid_size

    if width_limit is not None:
        max_x = max(min_x, width_limit - half_width - config.grid_size)
        x = min(max(x, min_x), max_x)
    if height_limit is not None:
        max_y = max(min_y, height_limit - half_height - config.grid_size)
        y = min(max(y, min_y), max_y)
    return _snap(x, config.grid_size), _snap(y, config.grid_size)


def _ensure_within_bounds(placements: list[ComponentPlacement], config: LayoutConfig) -> None:
    width_limit = config.max_width_px
    height_limit = config.max_height_px
    if width_limit is None and height_limit is None:
        return

    failures: list[str] = []
    for placement in placements:
        half_width, half_height = _COMPONENT_HALF_SIZES.get(placement.component_type, (60, 40))
        right = placement.x + half_width
        bottom = placement.y + half_height
        if width_limit is not None and right > width_limit:
            failures.append(
                f"{placement.component_id} exceeds width ({right}px > {width_limit}px)"
            )
        if height_limit is not None and bottom > height_limit:
            failures.append(
                f"{placement.component_id} exceeds height ({bottom}px > {height_limit}px)"
            )
    if failures:
        details = "\n".join(f"- {item}" for item in failures[:10])
        raise ValueError("Layout does not fit inside the calibrated build area.\n" + details)


def _placement_sort_key(placement: ComponentPlacement) -> tuple[int, int, int, int, str]:
    priority = 1 if placement.component_type == "LABEL" else 0
    return (placement.layer, priority, placement.y, placement.x, placement.component_id)


def _snap(value: int, grid: int) -> int:
    return round(value / grid) * grid
