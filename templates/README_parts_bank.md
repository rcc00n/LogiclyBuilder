# Parts Bank Setup

Create one reusable Logicly template file that contains exactly one clean copy of each component needed by the builder and a separate empty build area on the same canvas:

- `INPUT`
- `OUTPUT`
- `AND`
- `OR`
- `NOT`
- `XOR`

Practical setup:

1. Open Logicly and create a new document.
2. Drop one of each component on the canvas with generous spacing.
3. Leave a large empty area to the right or below the spare components. This will be the build area.
4. Save the file somewhere stable, for example `C:\LogiclyBuilder\logicly\template.logicly`.
5. During calibration, point the tool at that file and record:
   - the template file path
   - the empty build area origin
   - the center of each spare component
   - each pin location
6. Do not move the spare components after calibration. If you do, run calibration again.

The MVP copies components from the spare bank area and pastes them into the empty build area inside a copy of the same template file. It does not scrape Logicly's palette or parse Logicly's private file format.
