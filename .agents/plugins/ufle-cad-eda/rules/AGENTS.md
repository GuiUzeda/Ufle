# Ufle Hardware & CAD Workflow Rules

## Source of Truth vs. Interactive MCP Tools

This project separates **reproducible generation** from **interactive validation & ideation**:

1. **`generate/` (Reproducible Source of Truth — Git-Tracked)**
   - `generate/generate_pcb.py` generates the self-contained KiCad 10 libraries (`pcb/libs/`) and the base schematics/PCBs (`pcb/ufle_left/`, `pcb/ufle_right/`).
   - `generate/generate_plate.py` and `generate/generate_top_plate.py` generate parametric case/plate STLs into `case/`.
   - Any finalized mechanical coordinate, footprint tweak, pin assignment, or dimensional change should be captured back into `generate/` so the design stays deterministic and reproducible from code.
   - Note: Once manual copper routing tracks/zones are added to `pcb/ufle_{left,right}/*.kicad_pcb`, do **not** blindly overwrite routed PCBs with `generate_pcb.py` without preserving tracks/zones (or diffing first).

2. **`freecad` MCP (`neka-nat/freecad-mcp`) — Mechanical Validation, Measurement & Ideation**
   - Use FreeCAD MCP to inspect STEP/STL assemblies, measure clearances (e.g. `SuperMini nRF52840` height under `B.Cu`, `nice!view` display bezel fit, EC11 shaft/knob clearance, reset button hole alignment, battery bay volume), test mechanical ideas interactively, and validate tolerances before encoding final dimensions into `generate/`.
   - FreeCAD must be open with the `FreeCADMCP` RPC server running (`auto_start_rpc` is enabled in `~/.local/share/FreeCAD/v1-1/freecad_mcp_settings.json`).

3. **`konnect` MCP (`Konnect` for KiCad 10) — EDA Validation, Inspection & Routing**
   - Use Konnect MCP to inspect schematics and PCBs, run ERC/DRC, verify pad/hole/edge clearances, check netlists against `boards/shields/ufle/`, assist with routing and copper pours, and run JLCPCB/DFM checks prior to Gerber export.
   - Keep `boards/shields/ufle/ufle.dtsi`, `ufle_left.overlay`, and `ufle_right.overlay` strictly synchronized with any GPIO changes made in KiCad or `generate/generate_pcb.py`.

4. **`prusa` MCP (`https://mcp.prusa3d.com/mcp`) — 3D Printing & Slicer Validation**
   - Use Prusa MCP for printability checks, slicer/filament settings, and Prusa Connect / print job workflows for case/plate STLs in `case/`.
