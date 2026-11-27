# Logicly Builder

`logicly-builder` compiles a Boolean expression into a gate plan in WSL or Windows, then drives the real Logicly Windows desktop UI to assemble the circuit. The primary workflow is now palette-based placement: calibrate the left sidebar once, place blocks into a clean build area, and keep wiring calibration as an optional advanced step.

The project is split into:

- `shared/`: parser, AST, synthesis, truth-table verification, layout, serialization
- `cli/`: cross-platform command line entrypoint
- `windows_runner/`: Windows-native UI automation runner using `pywinauto` and `pyautogui`

## What Works

- Parses one Boolean assignment such as `OUT=((A&B)|!C)^D`
- Supports `!` or `NOT`, `&` or `AND`, `^` or `XOR`, `|` or `OR`
- Builds a deterministic gate-level netlist with `AND`, `OR`, `NOT`, `XOR`
- Verifies AST and synthesized netlist against a truth table
- Computes deterministic placements and wire plans on a configurable grid
- Serializes the build plan to JSON for WSL to hand off to Windows
- Runs a short Windows quick-calibration flow for canvas, build area, selection tool, and palette points
- Supports an optional advanced calibration flow for pin offsets and future wire drawing
- Automates palette placement, optional wire drawing, save, screenshots on failure, and resume state
- Supports an attach mode where the runner works on the already opened Logicly canvas without reopening the project file

## Manual Setup You Must Do Once

1. Install Logicly on Windows.
2. Create a Windows folder for this project, or use the same files from WSL via `/mnt/c/...`.
3. Prepare one Logicly canvas with a large empty build area.
4. Make sure the left palette can show `INPUT`, `OUTPUT`, `AND`, `OR`, `NOT`, and `XOR` during calibration.
5. If you want wire drawing later, create a temporary calibration canvas with one visible sample of each supported component.
6. Run the Windows venv setup and quick calibration flow.

## Directory Layout

```text
shared/           Compiler, synthesis, layout, serializer
windows_runner/   Windows-only automation layer
cli/              User-facing CLI
config/           Sample calibration and example expressions
scripts/          WSL -> Windows and Windows setup helpers
templates/        Parts-bank instructions
tests/            Shared-layer tests
build_artifacts/  Generated plans, runtime state, logs, screenshots
```

## WSL Setup

Use `python3` in WSL unless you already have `python` mapped.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-wsl.txt
python3 -m pytest -q
```

Preview a circuit plan without touching Windows:

```bash
python3 -m cli.main preview --expr "OUT=((A&B)|!C)^D"
```

## Windows Setup

Open PowerShell in the project directory and run:

```powershell
.\scripts\setup_windows_venv.ps1
```

That creates `.venv-windows` and installs:

- `pywinauto`
- `pyautogui`
- `Pillow`
- `pyperclip`

## Windows GUI

For a local Windows interface with buttons for calibration, preview, and build:

```powershell
.\scripts\run_gui.ps1
```

The GUI provides:

- expression input
- config path picker
- optional output file picker
- grid size
- `Placement only`, `Dry run`, and `Resume` toggles
- buttons for `Quick Calibrate`, `Advanced Calibrate`, `Preview`, `Build`
- buttons to open the artifacts folder, open the config file, load an expression file, and clear runtime state

The GUI saves its last-used values to `config/gui.local.json`.

## Calibration

Run quick calibration on Windows:

```powershell
.\.venv-windows\Scripts\python.exe -m windows_runner.main calibrate --mode quick --config config\calibration.local.json
```

Or from WSL:

```bash
python3 -m cli.main calibrate --mode quick
```

Quick calibration records:

- active Logicly window title
- canvas bounds
- grid size
- build-area origin
- selection-tool point
- palette points for `INPUT`, `OUTPUT`, `AND`, `OR`, `NOT`, `XOR`
- optional Logicly executable path and starter template path

Advanced calibration adds:

- pin offsets for each supported component type
- sample centers for optional fallback copy workflows

Run advanced calibration only if you want automatic wire drawing:

```powershell
.\.venv-windows\Scripts\python.exe -m windows_runner.main calibrate --mode advanced --config config\calibration.local.json
```

The result is written to `config/calibration.local.json`.

## Build Workflow

### Preview only

```bash
python3 -m cli.main preview --expr "OUT=((A&B)|!C)^D"
```

### Build from WSL

```bash
python3 -m cli.main build \
  --expr "OUT=((A&B)|!C)^D" \
  --config config/calibration.local.json \
  --output /mnt/c/LogiclyBuilder/builds/out.logicly
```

### Build from Windows

```powershell
.\.venv-windows\Scripts\python.exe -m cli.main build `
  --expr "OUT=((A&B)|!C)^D" `
  --config config\calibration.local.json `
  --output C:\LogiclyBuilder\builds\out.logicly
```

### Build from expression file

```bash
python3 -m cli.main build-file --file config/expressions/demo1.txt --output /mnt/c/LogiclyBuilder/builds/demo1.logicly
```

## Runtime Behavior

1. WSL or Windows CLI parses the expression and synthesizes a plan.
2. The plan is saved under `build_artifacts/build-plan-*.json`.
3. The Windows runner opens Logicly and the target file, or attaches to the current canvas.
4. For each component:
   - drag the calibrated palette item from the left sidebar into the planned location
5. After all parts are placed, the runner draws wires from calibrated pin offsets.
6. The runner saves the target file.

## Logging, Resume, and Debugging

Artifacts are written under `build_artifacts/`:

- `build-plan-*.json`: serialized build plans
- `runtime-state.json`: completed components and wires for resume
- `windows-runner.log.jsonl`: step-by-step operation log
- `screenshots/`: screenshots captured on failure

Resume a stopped build:

```bash
python3 -m cli.main build --expr "OUT=((A&B)|!C)^D" --output /mnt/c/LogiclyBuilder/builds/out.logicly --resume
```

Dry-run the Windows runner without moving the mouse:

```bash
python3 -m cli.main build --expr "OUT=((A&B)|!C)^D" --dry-run --output /mnt/c/LogiclyBuilder/builds/out.logicly
```

If your Logicly zoom or viewport changes when a file is reopened, set `use_current_canvas` to `true` in `config/calibration.local.json`, manually open the template or target document in Logicly, and keep that canvas active before running the build. In this mode the runner attaches to the existing window and does not reopen files.

If you only care about pleasant and reliable placement, leave `component_source_mode` on `palette` and keep `--placement-only` enabled. This is the default UX the project now optimizes for.

If you later want wire drawing, rerun calibration in `advanced` mode first. The runner now fails fast with a clear config error if `pin_offsets` are missing instead of attempting a low-quality wire build.

If your Logicly pastes a copied component back onto the source location instead of under the mouse cursor, set `paste_in_place` to `true`. The runner will then paste on top of the template component and immediately drag the newly selected copy into the build area.

If Logicly pastes new components into a fixed location regardless of click target, set `paste_spawn_mode` to `canvas_center`. The runner will assume the new component appears in the center of the visible canvas and drag it from there to the planned location.

If Logicly's clipboard path is unreliable but you still want to experiment with copy-based placement, set `duplication_mode` to `ctrl_drag`. In this mode the runner duplicates each calibrated source component by holding `Ctrl` and dragging from the source sample into the build area, which avoids clipboard state entirely.

## Assumptions and Limits

- MVP supports exactly one output assignment per command.
- The Windows runner assumes Logicly accepts standard `Ctrl+C`, `Ctrl+V`, and `Ctrl+S`.
- The primary workflow is calibrated palette placement in a single document.
- `INPUT` and `OUTPUT` labels can optionally be typed by double-clicking the pasted component. If that interaction does not work in your Logicly build, disable `enable_component_labels`.
- If you provide a new target path, configure `template_project_path`. The runner will copy that template to the target before building.
- The routing plan is logical and deterministic; actual wire creation still depends on advanced-calibrated pin offsets and a mouse-drag path.

## Tests

Run the shared-layer tests in WSL or Windows:

```bash
python3 -m pytest -q
```

The tests cover tokenization, precedence, parentheses, truth tables, AST vs netlist equivalence, layout sanity, and serialized plan round-tripping.
