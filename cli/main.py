from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from shared.ast_nodes import format_expr
from shared.layout import LayoutConfig
from shared.parser import parse_expression
from shared.serializer import save_build_plan
from shared.synthesize import build_plan_from_expression
from windows_runner.config_loader import load_config


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = PROJECT_ROOT / "build_artifacts"


def main() -> int:
    parser = argparse.ArgumentParser(description="Logicly Boolean circuit builder")
    subparsers = parser.add_subparsers(dest="command", required=True)

    preview_parser = subparsers.add_parser("preview", help="Compile expression and print the plan")
    _add_expression_args(preview_parser)
    preview_parser.add_argument("--grid-size", type=int, default=24)

    build_parser = subparsers.add_parser("build", help="Compile expression and invoke Windows runner")
    _add_expression_args(build_parser)
    build_parser.add_argument("--grid-size", type=int, default=24)
    build_parser.add_argument("--config", default="config/calibration.local.json")
    build_parser.add_argument("--output", help="Target Logicly file path to build")
    build_parser.add_argument("--dry-run", action="store_true")
    build_parser.add_argument("--resume", action="store_true")
    build_parser.add_argument("--skip-runner", action="store_true")
    build_parser.add_argument("--placement-only", action="store_true")

    build_file_parser = subparsers.add_parser("build-file", help="Build from expression file")
    build_file_parser.add_argument("--file", required=True)
    build_file_parser.add_argument("--grid-size", type=int, default=24)
    build_file_parser.add_argument("--config", default="config/calibration.local.json")
    build_file_parser.add_argument("--output", help="Target Logicly file path to build")
    build_file_parser.add_argument("--dry-run", action="store_true")
    build_file_parser.add_argument("--resume", action="store_true")
    build_file_parser.add_argument("--skip-runner", action="store_true")
    build_file_parser.add_argument("--placement-only", action="store_true")

    calibrate_parser = subparsers.add_parser("calibrate", help="Run Windows-side calibration")
    calibrate_parser.add_argument("--config", default="config/calibration.local.json")
    calibrate_parser.add_argument("--mode", choices=["quick", "advanced"], default="quick")

    args = parser.parse_args()
    if args.command == "preview":
        return do_preview(args.expr, grid_size=args.grid_size)
    if args.command == "build":
        return do_build(
            args.expr,
            grid_size=args.grid_size,
            config_path=args.config,
            output_path=args.output,
            dry_run=args.dry_run,
            resume=args.resume,
            skip_runner=args.skip_runner,
            placement_only=args.placement_only,
        )
    if args.command == "build-file":
        expression = Path(args.file).read_text(encoding="utf-8").strip()
        return do_build(
            expression,
            grid_size=args.grid_size,
            config_path=args.config,
            output_path=args.output,
            dry_run=args.dry_run,
            resume=args.resume,
            skip_runner=args.skip_runner,
            placement_only=args.placement_only,
        )
    if args.command == "calibrate":
        return run_windows_calibration(config_path=args.config, mode=args.mode)
    return 1


def _add_expression_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--expr", required=True, help="Boolean expression assignment such as OUT=((A&B)|!C)^D")


def do_preview(expression: str, *, grid_size: int) -> int:
    assignment = parse_expression(expression)
    plan = build_plan_from_expression(expression, layout_config=LayoutConfig(grid_size=grid_size))
    print("AST")
    print(f"  {assignment.output_name} = {format_expr(assignment.expression)}")
    print("\nNetlist")
    for gate in plan.netlist.gates:
        inputs = ", ".join(gate.inputs)
        print(f"  {gate.output} = {gate.gate_type}({inputs}) depth={gate.depth}")
    print("\nTruth table")
    for row in plan.truth_table:
        print(f"  {row}")
    print("\nPlacements")
    for placement in plan.placements:
        print(
            f"  {placement.component_id}: type={placement.component_type} label={placement.label} "
            f"xy=({placement.x},{placement.y}) layer={placement.layer}"
        )
    print("\nWires")
    for wire in plan.wires:
        print(
            f"  {wire.wire_id}: {wire.source_component}.{wire.source_pin} -> "
            f"{wire.target_component}.{wire.target_pin} route={wire.route_points}"
        )
    return 0


def do_build(
    expression: str,
    *,
    grid_size: int,
    config_path: str,
    output_path: str | None,
    dry_run: bool,
    resume: bool,
    skip_runner: bool,
    placement_only: bool,
) -> int:
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    runner_config = load_config(PROJECT_ROOT / config_path)
    layout_config = _layout_config_for_build(
        grid_size=grid_size,
        runner_config=runner_config,
        placement_only=placement_only,
    )
    plan = build_plan_from_expression(expression, layout_config=layout_config)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    plan_path = BUILD_DIR / f"build-plan-{timestamp}.json"
    save_build_plan(plan, plan_path)
    if skip_runner:
        print(f"Saved build plan to {plan_path}")
        return 0
    return invoke_windows_runner(
        mode="build",
        plan_path=plan_path,
        config_path=PROJECT_ROOT / config_path,
        output_path=output_path,
        dry_run=dry_run,
        resume=resume,
        placement_only=placement_only,
    )


def run_windows_calibration(*, config_path: str, mode: str) -> int:
    return invoke_windows_runner(
        mode="calibrate",
        config_path=PROJECT_ROOT / config_path,
        calibration_mode=mode,
    )


def invoke_windows_runner(
    *,
    mode: str,
    config_path: Path,
    plan_path: Path | None = None,
    output_path: str | None = None,
    calibration_mode: str | None = None,
    dry_run: bool = False,
    resume: bool = False,
    placement_only: bool = False,
) -> int:
    if os.name == "nt":
        cmd = [sys.executable, "-m", "windows_runner.main", mode, "--config", str(config_path)]
        if calibration_mode:
            cmd.extend(["--mode", calibration_mode])
        if plan_path is not None:
            cmd.extend(["--plan", str(plan_path)])
        if output_path:
            cmd.extend(["--output", output_path])
        if dry_run:
            cmd.append("--dry-run")
        if resume:
            cmd.append("--resume")
        if placement_only:
            cmd.append("--placement-only")
        return subprocess.call(cmd, cwd=PROJECT_ROOT)

    plan_arg = ["-Plan", _to_windows_path(plan_path)] if plan_path else []
    output_arg = ["-Output", _to_windows_path(output_path)] if output_path else []
    calibration_mode_arg = ["-CalibrationMode", calibration_mode] if calibration_mode else []
    dry_arg = ["-DryRun"] if dry_run else []
    resume_arg = ["-Resume"] if resume else []
    placement_only_arg = ["-PlacementOnly"] if placement_only else []
    script = _to_windows_path(PROJECT_ROOT / "scripts" / "run_windows.ps1")
    config = _to_windows_path(config_path)
    cmd = [
        "powershell.exe",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        script,
        "-Mode",
        mode,
        "-Config",
        config,
        *calibration_mode_arg,
        *plan_arg,
        *output_arg,
        *dry_arg,
        *resume_arg,
        *placement_only_arg,
    ]
    return subprocess.call(cmd, cwd=PROJECT_ROOT)


def _to_windows_path(value: str | Path | None) -> str:
    if value is None:
        return ""
    path_value = str(value)
    if ":" in path_value or "\\" in path_value:
        return path_value
    result = subprocess.run(
        ["wslpath", "-w", path_value],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _layout_config_for_build(
    *,
    grid_size: int,
    runner_config: dict,
    placement_only: bool,
) -> LayoutConfig:
    layout = LayoutConfig(grid_size=grid_size)
    layout = replace(layout, manual_input_labels=False)

    bounds = runner_config.get("canvas_bounds")
    origin = runner_config.get("build_origin")
    if not _has_int_list(bounds, expected_length=4) or not _has_int_list(origin, expected_length=2):
        return layout

    left, top, width, height = (int(item) for item in bounds[:4])
    origin_x, origin_y = (int(item) for item in origin[:2])
    max_width_px = max((left + width) - origin_x - grid_size, grid_size * 8)
    max_height_px = max((top + height) - origin_y - grid_size, grid_size * 8)
    return replace(layout, max_width_px=max_width_px, max_height_px=max_height_px)


def _has_int_list(value: object, *, expected_length: int) -> bool:
    if not isinstance(value, list) or len(value) < expected_length:
        return False
    return all(isinstance(item, int) for item in value[:expected_length])


if __name__ == "__main__":
    raise SystemExit(main())
