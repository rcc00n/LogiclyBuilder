from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class ExecutionState:
    plan_path: str
    placed_components: set[str] = field(default_factory=set)
    drawn_wires: set[str] = field(default_factory=set)
    started_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def mark_component(self, component_id: str) -> None:
        self.placed_components.add(component_id)
        self.updated_at = datetime.now().isoformat()

    def mark_wire(self, wire_id: str) -> None:
        self.drawn_wires.add(wire_id)
        self.updated_at = datetime.now().isoformat()


def load_state(path: str | Path, *, plan_path: str) -> ExecutionState:
    state_path = Path(path)
    if not state_path.exists():
        return ExecutionState(plan_path=plan_path)
    data = json.loads(state_path.read_text(encoding="utf-8"))
    return ExecutionState(
        plan_path=data["plan_path"],
        placed_components=set(data.get("placed_components", [])),
        drawn_wires=set(data.get("drawn_wires", [])),
        started_at=data.get("started_at", datetime.now().isoformat()),
        updated_at=data.get("updated_at", datetime.now().isoformat()),
    )


def save_state(state: ExecutionState, path: str | Path) -> Path:
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(
            {
                "plan_path": state.plan_path,
                "placed_components": sorted(state.placed_components),
                "drawn_wires": sorted(state.drawn_wires),
                "started_at": state.started_at,
                "updated_at": state.updated_at,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return state_path

