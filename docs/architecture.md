# Architecture

The compiler produces plans for CLI inspection and for the Windows runner. Desktop calibration does not enter expression parsing or truth-table evaluation.

## Compilation

1. `shared/tokenizer.py` converts identifiers, operators, parentheses and assignment into tokens.
2. `shared/parser.py` builds the assignment AST using operator precedence.
3. `shared/synthesize.py` emits gates and computes signal depths.
4. Every input combination is evaluated against AST and netlist. A mismatch stops compilation.
5. `shared/layout.py` assigns component positions and logical wire routes. Optional canvas bounds wrap large layouts.
6. `shared/serializer.py` converts plans to and from JSON.

The sample `OUT=((A&B)|!C)^D` produces four gates, four inputs, one output and sixteen verification rows. `examples/demo-plan.json` contains the serialized result.

## Desktop boundary

`cli/main.py` invokes the runner directly on Windows or hands it off through PowerShell from WSL. The GUI uses the same command layer.

Calibration records visible canvas and palette coordinates in a local JSON file. Advanced calibration adds component pin offsets. `windows_runner/validation.py` checks requirements before a build.

The runner can attach to an open canvas or open a configured template, place components, optionally draw wires, and save the document. Runtime state records completed steps for resume. Logs and failure screenshots stay under ignored `build_artifacts/`.

## Boundaries

The truth-table check verifies the synthesized logical netlist. It does not inspect the final application's electrical connectivity. Desktop rendering and input automation need manual validation on the actual Windows workstation.

No Logicly executable, user calibration, personal screenshot or private runtime state is distributed here.
