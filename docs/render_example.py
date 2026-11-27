"""Regenerate the README illustration and JSON from the actual compiler plan."""
from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shared.serializer import save_build_plan
from shared.synthesize import build_plan_from_expression


def main() -> None:
    plan = build_plan_from_expression("OUT=((A&B)|!C)^D")
    save_build_plan(plan, ROOT / "examples" / "demo-plan.json")
    components = {p.component_id: p for p in plan.placements}
    # This is a documentation rendering of the logical plan, not native Logicly geometry.
    coordinates = {p.component_id: (100 + p.x * 2, 110 + p.y * 1.1) for p in plan.placements}
    width = int(max(x for x, y in coordinates.values()) + 120)
    height = int(max(y for x, y in coordinates.values()) + 90)
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Compiler plan for OUT=((A&amp;B)|!C)^D</title>',
        '<desc id="desc">Four inputs feed AND, NOT, OR and XOR gates. The diagram is generated from the verified netlist.</desc>',
        f'<rect width="{width}" height="{height}" rx="14" fill="#f3f6f8"/>',
        '<text x="28" y="35" fill="#273d50" font-family="Arial,sans-serif" font-size="16" font-weight="700">VERIFIED COMPILER PLAN</text>',
    ]
    for wire in plan.wires:
        source, target = components[wire.source_component], components[wire.target_component]
        sx, sy = coordinates[source.component_id]
        tx, ty = coordinates[target.component_id]
        sx += 33
        tx -= 33
        if wire.target_pin == "in1": ty -= 10
        if wire.target_pin == "in2": ty += 10
        middle = (sx + tx) / 2
        svg.append(f'<path d="M{sx:g} {sy:g}H{middle:g}V{ty:g}H{tx:g}" fill="none" stroke="#7391a6" stroke-width="2.3"/>')
    for identifier, component in components.items():
        x, y = coordinates[identifier]
        is_gate = component.component_type not in {"INPUT", "OUTPUT"}
        fill = "#163e51" if is_gate else "#ffffff"
        text = "#f5fbff" if is_gate else "#273d50"
        label = component.component_type if is_gate else component.label
        svg.append(f'<rect x="{x-33:g}" y="{y-23:g}" width="66" height="46" rx="9" fill="{fill}" stroke="#7793a7" stroke-width="1.5"/>')
        svg.append(f'<text x="{x:g}" y="{y+5:g}" text-anchor="middle" fill="{text}" font-family="Consolas,monospace" font-size="15">{html.escape(label)}</text>')
        if is_gate:
            svg.append(f'<text x="{x:g}" y="{y+41:g}" text-anchor="middle" fill="#627b8e" font-family="Consolas,monospace" font-size="12">{component.signal_name}</text>')
    svg.append('</svg>')
    (ROOT / "docs" / "assets" / "example-circuit.svg").write_text("\n".join(svg), encoding="utf-8")
    print(f"Rendered {len(plan.netlist.gates)} gates; verified {len(plan.truth_table)} rows.")


if __name__ == "__main__":
    main()
