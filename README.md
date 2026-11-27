<p align="center"><img src="docs/assets/banner.svg" alt="Logicly Builder — Boolean expressions to verified gate plans" width="100%"></p>

<p align="center">
  <a href="https://github.com/rcc00n/LogiclyBuilder/actions/workflows/ci.yml"><img src="https://github.com/rcc00n/LogiclyBuilder/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-356E94?style=flat-square" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Compiler-Windows%20%C2%B7%20Linux%20%C2%B7%20WSL-334155?style=flat-square" alt="Cross-platform compiler">
  <img src="https://img.shields.io/badge/Desktop%20runner-Windows-334155?style=flat-square" alt="Windows desktop runner">
</p>

<p align="center"><a href="#try-it-in-a-minute">Quick start</a> · <a href="docs/usage.md">Windows guide</a> · <a href="docs/architecture.md">Architecture</a> · <a href="docs/README.ru.md">Русский</a></p>

Logicly Builder turns a Boolean expression into a deterministic circuit plan, checks its truth table, and can place the resulting gates in the **Logicly Windows desktop application** through a calibrated UI runner.

The compiler and preview run without Logicly. Desktop building requires your own Logicly installation and local screen calibration.

## From expression to circuit

```text
OUT=((A&B)|!C)^D

n1 = AND(A, B)
n2 = NOT(C)
n3 = OR(n1, n2)
n4 = XOR(n3, D)
OUT = n4
```

<img src="docs/assets/example-circuit.svg" alt="Generated compiler diagram: four inputs, AND, NOT, OR, XOR and one output" width="100%">

<sub>This illustration is rendered from the compiler plan. It is not a screenshot of a completed Logicly build.</sub>

## What it does

| Stage | Result |
| --- | --- |
| Parse | One output assignment; parentheses; `!` / `NOT`, `&` / `AND`, `^` / `XOR`, `\|` / `OR` |
| Synthesize | A gate-level netlist using AND, OR, NOT and XOR |
| Verify | Exhaustive comparison of AST and netlist results for every input combination |
| Lay out | Grid-aligned component positions, layer ordering, wrapping and wire routes |
| Export | A JSON plan with netlist, placements, wires and truth table |
| Build on Windows | Calibrated palette placement, optional wire drawing, save and resume state |

## Try it in a minute

Requires **Python 3.10+**. Run from the repository root:

```bash
git clone https://github.com/rcc00n/LogiclyBuilder.git
cd LogiclyBuilder
python -m venv .venv
```

Activate the environment:

```bash
# Linux / WSL
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

Install and preview:

```bash
python -m pip install -e ".[dev]"
logicly-builder preview --expr "OUT=((A&B)|!C)^D"
python -m pytest -q
```

The preview prints the AST, netlist, truth table, placements and wire routes. This example produces **4 gates and 16 truth-table rows**. [`examples/demo-plan.json`](examples/demo-plan.json) is an actual serialized compiler result.

Without installing an entry point, use `python -m cli.main preview --expr "OUT=A&B"`.

## Build in the Windows application

1. Install [Logicly](https://logic.ly/) and open a document with an empty build area.
2. Set up the Windows environment and open the GUI:

   ```powershell
   .\scripts\setup_windows_venv.ps1
   .\scripts\run_gui.ps1
   ```

3. Run **Quick Calibrate** to record the canvas, build origin and palette points.
4. Start with **Placement only**. Use **Advanced Calibrate** before enabling automatic wiring.

The GUI provides expression input, configuration selection, preview, build, dry-run, resume and access to local artifacts. Calibration and preferences stay in ignored `config/*.local.json` files.

Placement-only build from the Windows terminal:

```powershell
.\.venv-windows\Scripts\python.exe -m cli.main build `
  --expr "OUT=((A&B)|!C)^D" `
  --config config\calibration.local.json `
  --placement-only
```

The runner controls the mouse and keyboard. Keep the calibrated window visible and avoid desktop interaction during a build. PyAutoGUI's corner fail-safe is enabled. Read the [full guide](docs/usage.md) before running automation.

## Design

```mermaid
flowchart LR
    E[Boolean expression] --> P[Tokenizer and parser]
    P --> A[AST]
    A --> N[Gate synthesis]
    A --> V[Truth-table check]
    N --> V
    V --> L[Layout and wire plan]
    L --> J[JSON plan]
    J --> C[CLI preview]
    J --> W[Calibrated Windows runner]
    W --> D[Logicly desktop]
```

| Directory | Responsibility |
| --- | --- |
| [`shared/`](shared/) | Language, AST, synthesis, simulation, layout and serialization |
| [`cli/`](cli/) | Preview, build, build-file and calibration commands |
| [`windows_runner/`](windows_runner/) | GUI, calibration, placement, wiring and recovery |
| [`config/`](config/) | Safe sample configuration and expression examples |
| [`scripts/`](scripts/) | Windows setup, launchers and WSL handoff |
| [`tests/`](tests/) | Compiler, layout, round-trip and configuration tests |

## Scope and verification

- **Compiler and configuration tests:** CI runs on Ubuntu and Windows with Python 3.10 and 3.12, including the CLI example and package build.
- **Desktop interaction:** depends on Logicly version, DPI, zoom, palette visibility and calibration. CI does not open or drive a Logicly window.
- **Wiring:** optional and calibration-sensitive. Logical routes do not prove that the desktop application accepted every connection.
- **Scale:** verification enumerates `2^n` input combinations. This tool is intended for small educational circuits.
- **Language:** one output assignment per command; no multi-output synthesis or HDL import is claimed.

The two original local commits are retained. Current source and repository presentation are published in a new commit; development dates were not reconstructed.

## Attribution and licensing

Logicly is a separate application and is not bundled here. This independent tool is not affiliated with its publisher. Dependencies are installed from their upstream distributions.

Original package metadata credits OpenAI Codex; that attribution is retained. No new project-wide software license was selected for this publication. See [third-party notes](THIRD_PARTY_NOTICES.md).
