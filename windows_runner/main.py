from __future__ import annotations

import argparse
from pathlib import Path

from shared.serializer import load_build_plan

from .calibration import run_calibration
from .config_loader import load_config
from .logicly_driver import LogiclyDriver
from .recovery import load_state, save_state


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = PROJECT_ROOT / "build_artifacts"


def main() -> int:
    parser = argparse.ArgumentParser(description="Windows Logicly automation runner")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build_parser = subparsers.add_parser("build", help="Execute a serialized build plan in Logicly")
    build_parser.add_argument("--plan", required=True)
    build_parser.add_argument("--config", required=True)
    build_parser.add_argument("--output")
    build_parser.add_argument("--dry-run", action="store_true")
    build_parser.add_argument("--resume", action="store_true")
    build_parser.add_argument("--placement-only", action="store_true")

    calibrate_parser = subparsers.add_parser("calibrate", help="Capture calibration points")
    calibrate_parser.add_argument("--config", required=True)
    calibrate_parser.add_argument("--mode", choices=["quick", "advanced"], default="quick")

    args = parser.parse_args()
    if args.command == "calibrate":
        run_calibration(args.config, mode=args.mode)
        return 0
    if args.command == "build":
        config = load_config(args.config)
        plan = load_build_plan(args.plan)
        BUILD_DIR.mkdir(parents=True, exist_ok=True)
        state_path = BUILD_DIR / "runtime-state.json"
        if args.resume:
            state = load_state(state_path, plan_path=str(args.plan))
        else:
            state = load_state("__new_state__", plan_path=str(args.plan))
        state._persist = lambda: save_state(state, state_path)
        driver = LogiclyDriver(
            config=config,
            dry_run=args.dry_run,
            log_path=BUILD_DIR / "windows-runner.log.jsonl",
            screenshot_dir=BUILD_DIR / "screenshots",
        )
        try:
            driver.build(plan, target_path=args.output, state=state, placement_only=args.placement_only)
        finally:
            save_state(state, state_path)
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
