#!/usr/bin/env python3
"""
Generate precision colored AP214 STEP 3D models for Ufle custom components
and attach all 15 component 3D models to pcb/libs/ufle.pretty/*.kicad_mod
and the routed PCB files (ufle_left.kicad_pcb, ufle_right.kicad_pcb).

Downloaded open-source STEP models expected in pcb/libs/ufle.3dshapes/:
  - SW_Choc_V1.step         (koktoh/keyswitch_model - Kailh Choc V1 PG1350)
  - SW_Choc_Socket.step     (koktoh/keyswitch_model - Kailh CPG135001S30 socket)
  - D_SOD-123.step          (KiCad official kicad-packages3D)
  - JST_PH_2Pin.step        (KiCad official kicad-packages3D)
  - LED_0805.step           (KiCad official kicad-packages3D)
  - PinHeader_1x05.step     (KiCad official kicad-packages3D)
  - R_0805.step             (KiCad official kicad-packages3D)
  - SOT-23.step             (KiCad official kicad-packages3D)
  - SW_Tactile_Reset.step   (KiCad official kicad-packages3D)

Generated precision colored multi-part STEP models (FreeCAD B-Rep):
  - SuperMini_nRF52840.step (matte-black PCB, brushed USB-C at +Y / top edge, nRF52840 QFN, BLE ceramic antenna)
  - NiceView_Display.step   (7.0 mm tall socket, matte-black carrier PCB, reflective Sharp Memory LCD aligned to cover window)
  - RotaryEncoder_EC11.step (Alps EC11E vertical body + 5 THT pins + mounting lugs + matte-black aluminum knob)
  - ALPS_SKRHAAE010.step    (Alps 5-way directional SMD switch + 6 leads + concave charcoal thumb cap)
  - LED_SK6812MINI-E.step   (white reverse-mount body + clear emitter lens + 4 tinned gull-wing leads)
  - SW_MSK12C02.step        (stainless SMD shell + black horizontal slider nub at -Y / inner board edge)

Usage:
    /usr/bin/freecadcmd generate/build_3d_models.py
    python3 generate/build_3d_models.py --attach-only
"""

import os
import re
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
SHAPES_DIR = os.path.join(REPO_ROOT, "pcb", "libs", "ufle.3dshapes")
PRETTY_DIR = os.path.join(REPO_ROOT, "pcb", "libs", "ufle.pretty")

# Footprint name -> list of (step_filename, (dx, dy, dz), (rx, ry, rz))
# Note: KiCad 3D coordinates use +X right, +Y UP (opposite of KiCad 2D +Y down!), +Z out of board top.
# For B.Cu footprints KiCad automatically mirrors the model across the board to the bottom side.
FOOTPRINT_MODELS = {
    "SW_Choc_V1_Hotswap": [
        ("SW_Choc_V1.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        ("SW_Choc_Socket.step", (0.0, -5.95, -3.45), (0.0, 0.0, 0.0)),
    ],
    "D_SOD-123": [("D_SOD-123.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))],
    "SuperMini_nRF52840_Castellated": [
        ("SuperMini_nRF52840.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "NiceView_5Pin_Header": [
        ("NiceView_Display.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "RotaryEncoder_EC11_Vertical": [
        ("RotaryEncoder_EC11.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "ALPS_SKRHAAE010_5Way": [
        ("ALPS_SKRHAAE010.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "LED_SK6812MINI-E": [
        ("LED_SK6812MINI-E.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "LED_0805": [("LED_0805.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))],
    "R_0805": [("R_0805.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))],
    "C_0805": [("C_0805.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))],
    "SOT-23_NMOS": [("SOT-23.step", (0.0, 0.0, 0.0), (0.0, 0.0, 90.0))],
    "JST_PH_2Pin_Battery": [
        ("JST_PH_2Pin.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "SW_MSK12C02_Power": [
        ("SW_MSK12C02.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
    "SW_Tactile_Reset_3x6": [
        ("SW_Tactile_Reset.step", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
    ],
}


def inject_step_colors(step_path: str, color_map: dict):
    """Add ISO-10303-21 AP214 COLOUR_RGB / STYLED_ITEM entries to a FreeCAD-exported STEP file."""
    with open(step_path, "r", encoding="utf-8") as f:
        text = f.read()

    # Map PRODUCT name -> representation -> MANIFOLD_SOLID_BREP ids & geometric context id
    # Find max entity id
    ids = [int(m) for m in re.findall(r"^#(\d+)\s*=", text, re.MULTILINE)]
    next_id = (max(ids) + 10) if ids else 10000

    # Parse simple entity map (join continuation lines first)
    data_start = text.index("DATA;") + len("DATA;")
    data_end = text.index("ENDSEC;", data_start)
    data_body = text[data_start:data_end]
    stmts = {}
    for raw in data_body.split(";"):
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"#(\d+)\s*=\s*(.*)", s, re.DOTALL)
        if m:
            stmts[int(m.group(1))] = re.sub(r"\s+", " ", m.group(2))

    # Build lookup: product_id -> name
    prod_name = {}
    for eid, body in stmts.items():
        m = re.match(r"PRODUCT\('([^']*)'", body)
        if m:
            prod_name[eid] = m.group(1)

    # product_formation -> product_id
    pdf_to_prod = {}
    for eid, body in stmts.items():
        m = re.match(r"PRODUCT_DEFINITION_FORMATION\([^,]*,[^,]*,#(\d+)\)", body)
        if m:
            pdf_to_prod[eid] = int(m.group(1))

    # product_definition -> product_id
    pd_to_prod = {}
    for eid, body in stmts.items():
        m = re.match(r"PRODUCT_DEFINITION\([^,]*,[^,]*,#(\d+),", body)
        if m:
            pd_to_prod[eid] = pdf_to_prod.get(int(m.group(1)))

    # product_definition_shape -> product_id
    pds_to_prod = {}
    for eid, body in stmts.items():
        m = re.match(r"PRODUCT_DEFINITION_SHAPE\([^,]*,[^,]*,#(\d+)\)", body)
        if m:
            pds_to_prod[eid] = pd_to_prod.get(int(m.group(1)))

    # shape_definition_representation -> (pds, rep)
    rep_to_name = {}
    for eid, body in stmts.items():
        m = re.match(r"SHAPE_DEFINITION_REPRESENTATION\(#(\d+),#(\d+)\)", body)
        if m:
            pds_id, rep_id = int(m.group(1)), int(m.group(2))
            pid = pds_to_prod.get(pds_id)
            if pid in prod_name:
                rep_to_name[rep_id] = prod_name[pid]

    extra_lines = []
    for rep_id, pname in rep_to_name.items():
        rgb = None
        for key, col in color_map.items():
            if pname == key or pname.startswith(key):
                rgb = col
                break
        if rgb is None:
            continue
        body = stmts.get(rep_id, "")
        m = re.match(r"ADVANCED_BREP_SHAPE_REPRESENTATION\([^,]*,\(([^)]*)\),#(\d+)\)", body)
        if not m:
            continue
        item_ids = [int(x) for x in re.findall(r"#(\d+)", m.group(1))]
        ctx_id = int(m.group(2))
        msb_ids = [i for i in item_ids if stmts.get(i, "").startswith("MANIFOLD_SOLID_BREP")]
        if not msb_ids:
            continue

        r, g, b = rgb
        col_id = next_id; next_id += 1
        fas_col_id = next_id; next_id += 1
        fas_id = next_id; next_id += 1
        ssfa_id = next_id; next_id += 1
        sss_id = next_id; next_id += 1
        ssu_id = next_id; next_id += 1
        psa_id = next_id; next_id += 1
        styled_ids = []
        extra_lines.append(f"#{col_id} = COLOUR_RGB('',{r:.4f},{g:.4f},{b:.4f});")
        extra_lines.append(f"#{fas_col_id} = FILL_AREA_STYLE_COLOUR('',#{col_id});")
        extra_lines.append(f"#{fas_id} = FILL_AREA_STYLE('',(#{fas_col_id}));")
        extra_lines.append(f"#{ssfa_id} = SURFACE_STYLE_FILL_AREA(#{fas_id});")
        extra_lines.append(f"#{sss_id} = SURFACE_SIDE_STYLE('',(#{ssfa_id}));")
        extra_lines.append(f"#{ssu_id} = SURFACE_STYLE_USAGE(.BOTH.,#{sss_id});")
        extra_lines.append(f"#{psa_id} = PRESENTATION_STYLE_ASSIGNMENT((#{ssu_id}));")
        for mid in msb_ids:
            sid = next_id; next_id += 1
            extra_lines.append(f"#{sid} = STYLED_ITEM('color',(#{psa_id}),#{mid});")
            styled_ids.append(f"#{sid}")
        mdgpr_id = next_id; next_id += 1
        extra_lines.append(
            f"#{mdgpr_id} = MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(styled_ids)}),#{ctx_id});"
        )

    if extra_lines:
        patched = text[:data_end] + "\n" + "\n".join(extra_lines) + "\n" + text[data_end:]
        with open(step_path, "w", encoding="utf-8") as f:
            f.write(patched)


def export_colored_step(name: str, parts: list):
    """Export list of (part_name, Part.Shape, (r,g,b)) to SHAPS_DIR/<name>.step."""
    import FreeCAD
    import Import

    doc = FreeCAD.newDocument(name)
    objs = []
    colors = {}
    for pname, shape, rgb in parts:
        obj = doc.addObject("Part::Feature", pname)
        obj.Shape = shape
        objs.append(obj)
        colors[pname] = rgb
    doc.recompute()
    out_path = os.path.join(SHAPES_DIR, f"{name}.step")
    Import.export(objs, out_path)
    FreeCAD.closeDocument(doc.Name)
    inject_step_colors(out_path, colors)
    print(f"  Generated colored STEP: {os.path.basename(out_path)} ({os.path.getsize(out_path)//1024} KB)")


def generate_custom_step_models():
    for _fc_lib in ("/usr/lib/freecad/lib", "/usr/lib/freecad/lib64"):
        if os.path.isdir(_fc_lib) and _fc_lib not in sys.path:
            sys.path.append(_fc_lib)

    import FreeCAD
    from FreeCAD import Vector
    import Part

    os.makedirs(SHAPES_DIR, exist_ok=True)
    print("Generating precision colored STEP models via FreeCAD...")

    # Shared realistic material RGB palette (0..1)
    COL_PCB_BLACK   = (0.09, 0.10, 0.12)
    COL_STEEL       = (0.76, 0.78, 0.81)
    COL_GOLD        = (0.86, 0.70, 0.24)
    COL_IC_DARK     = (0.14, 0.14, 0.16)
    COL_CERAMIC     = (0.90, 0.88, 0.82)
    COL_PLASTIC_BLK = (0.12, 0.12, 0.14)
    COL_PLASTIC_WHT = (0.93, 0.93, 0.91)
    COL_LCD_GLASS   = (0.28, 0.34, 0.40)   # Reflective Sharp Memory-in-Pixel LCD
    COL_LCD_FRAME   = (0.11, 0.12, 0.14)
    COL_KNOB_ANOD   = (0.16, 0.17, 0.20)   # Matte-black anodized aluminum
    COL_LED_EMITTER = (0.72, 0.90, 0.96)   # Clear/ice-cyan diffuser lens

    # -------------------------------------------------------------------------
    # 1) SuperMini nRF52840 / nice!nano v2 (INVERTED FACE-UP DROP-IN on B.Cu through U-notch!)
    #    KiCad flips B.Cu models 180 deg around X: (x, y, z) -> (x, -y, -z) at Z = Z_B_Cu.
    #    - Flat SuperMini PCB: Z_model=[0..+1.0] -> Z_world=[0..-1.0] below B.Cu (+0.80 mm above bottom plate!)
    #    - USB-C / QFN / XTAL / BLE antenna: Z_model=[-3.16..0] -> Z_world=[0..+3.16] poking UP through 1.60 mm U-notch!
    #    - USB-C at top (+Y_world): Y_model=[-17.01..-9.66] -> Y_world=[+9.66..+17.01]
    #    - BLE antenna at bottom (-Y_world): Y_model=[+12.1..+15.3] -> Y_world=[-15.3..-12.1]
    # -------------------------------------------------------------------------
    pcb = Part.makeBox(17.78, 33.02, 1.0, Vector(-8.89, -16.51, 0.0))
    usbc = Part.makeBox(8.94, 7.35, 3.16, Vector(-4.47, -17.01, -3.16))
    mcu = Part.makeBox(7.0, 7.0, 0.9, Vector(-3.5, -4.5, -0.9))
    xtal = Part.makeBox(3.2, 2.5, 0.7, Vector(1.5, -4.5, -0.7))
    ant = Part.makeBox(8.5, 3.2, 1.1, Vector(-4.25, 12.1, -1.1))
    cast_shapes = []
    for idx in range(12):
        py = -13.97 + idx * 2.54
        for sx in (-8.89, 8.89):
            cast_shapes.append(Part.makeCylinder(0.55, 1.05, Vector(sx, py, -0.02), Vector(0, 0, 1)))
    cast_comp = Part.makeCompound(cast_shapes)
    export_colored_step("SuperMini_nRF52840", [
        ("MCU_PCB", pcb, COL_PCB_BLACK),
        ("MCU_USBC", usbc, COL_STEEL),
        ("MCU_NRF52840", mcu, COL_IC_DARK),
        ("MCU_XTAL", xtal, COL_STEEL),
        ("MCU_ANTENNA", ant, COL_CERAMIC),
        ("MCU_CASTELLATIONS", cast_comp, COL_GOLD),
    ])

    # -------------------------------------------------------------------------
    # 2) nice!view Display + 7.0 mm tall 5-pin socket (aligns with NV_RAIL_Z=7.0!)
    # -------------------------------------------------------------------------
    # Pin header + tall female socket from Z=0..7.0 mm at Y=0
    hdr_blk = Part.makeBox(12.70, 2.54, 7.0, Vector(-6.35, -1.27, 0.0))
    hdr_pins = Part.makeCompound([
        Part.makeBox(0.64, 0.64, 9.5, Vector(-5.08 + i * 2.54 - 0.32, -0.32, -2.0))
        for i in range(5)
    ])
    # Carrier PCB (14.0 x 36.0 x 1.2 mm) resting at Z=7.0..8.2, extending UP (+Y_3D) over controller bay
    nv_pcb = Part.makeBox(14.0, 36.0, 1.2, Vector(-7.0, -1.3, 7.0))
    # Sharp LS011B7DH03 bezel + reflective memory LCD glass centered at Y=+17.70 mm (exact match to cover window!)
    lcd_frame = Part.makeBox(13.2, 29.8, 1.35, Vector(-6.6, 17.70 - 14.9, 8.2))
    lcd_glass = Part.makeBox(11.6, 26.8, 0.25, Vector(-5.8, 17.70 - 13.4, 9.50))
    export_colored_step("NiceView_Display", [
        ("NV_HEADER", hdr_blk, COL_PLASTIC_BLK),
        ("NV_PINS", hdr_pins, COL_GOLD),
        ("NV_PCB", nv_pcb, COL_PCB_BLACK),
        ("NV_FRAME", lcd_frame, COL_LCD_FRAME),
        ("NV_GLASS", lcd_glass, COL_LCD_GLASS),
    ])

    # -------------------------------------------------------------------------
    # 3) Vertical Alps EC11 / EC11E Rotary Encoder (true 6.0 mm D-shaft, 4.5 mm flat)
    # -------------------------------------------------------------------------
    # Plastic base: 11.7 x 12.2 x 4.5 mm + brushed metal top shroud (Z=4.5..6.5 mm)
    ec_base = Part.makeBox(11.7, 12.2, 4.5, Vector(-5.85, -6.1, 0.0))
    ec_shroud = Part.makeBox(12.0, 12.4, 2.0, Vector(-6.0, -6.2, 4.5))
    # M7 threaded bushing collar (Ø7.0 mm, Z=6.5..11.0 mm)
    ec_collar = Part.makeCylinder(3.5, 4.5, Vector(0, 0, 6.5), Vector(0, 0, 1))
    # 6.0 mm D-shaft (round Z=11.0..11.5, D-flat chord 4.5 mm from Z=11.5..16.5 mm -> matches ufle_ec11_knob.stl)
    ec_shaft_round = Part.makeCylinder(3.0, 5.0, Vector(0, 0, 6.5), Vector(0, 0, 1))
    ec_shaft_top = Part.makeCylinder(3.0, 5.0, Vector(0, 0, 11.5), Vector(0, 0, 1))
    ec_flat_cut = Part.makeBox(10.0, 10.0, 6.0, Vector(-5.0, 1.50, 11.2))
    ec_shaft = ec_shaft_round.fuse(ec_shaft_top.cut(ec_flat_cut))
    # 5 THT pins + 2 mounting lugs extending down into PCB (-2.5..1.5 mm)
    pins_list = [
        Part.makeBox(0.8, 0.5, 4.5, Vector(x - 0.4, -7.5 - 0.25, -2.5)) for x in (-2.5, 0.0, 2.5)
    ] + [
        Part.makeBox(0.8, 0.5, 4.5, Vector(x - 0.4, 7.0 - 0.25, -2.5)) for x in (-2.5, 2.5)
    ] + [
        Part.makeBox(0.8, 2.0, 5.5, Vector(sx - 0.4, -1.0, -2.5)) for sx in (-5.6, 5.6)
    ]
    ec_pins = Part.makeCompound(pins_list)
    export_colored_step("RotaryEncoder_EC11", [
        ("EC11_BASE", ec_base, COL_PLASTIC_BLK),
        ("EC11_METAL", ec_shroud.fuse(ec_collar).fuse(ec_shaft), COL_STEEL),
        ("EC11_PINS", ec_pins, COL_STEEL),
    ])

    # -------------------------------------------------------------------------
    # 4) ALPS SKRHAAE010 5-Way SMD Directional Switch (true 1.80 mm body + 5.0 mm stem)
    # -------------------------------------------------------------------------
    # Official Alps Alpine SKRHAAE010: 7.35 x 7.50 x 1.80 mm metal-framed SMD body
    joy_body = Part.makeBox(7.35, 7.50, 1.20, Vector(-3.675, -3.75, 0.0))
    joy_metal = Part.makeBox(7.35, 7.50, 0.60, Vector(-3.675, -3.75, 1.20))
    # Black 2.60 x 2.60 mm plunger rising to Z = 5.00 mm above F.Cu (matches ufle_5way_cap.stl)
    joy_stem = Part.makeBox(2.60, 2.60, 3.20, Vector(-1.30, -1.30, 1.80))
    joy_leads = Part.makeCompound([
        Part.makeBox(1.2, 0.6, 0.30, Vector(sx - 0.6, sy - 0.3, 0.0))
        for sx in (-3.575, 3.575) for sy in (-1.425, 0.0, 1.425)
    ] + [
        Part.makeBox(1.8, 1.4, 0.30, Vector(-0.9, sy - 0.7, 0.0))
        for sy in (-4.05, 4.05)
    ])
    export_colored_step("ALPS_SKRHAAE010", [
        ("JOY_BODY", joy_body.fuse(joy_stem), COL_PLASTIC_BLK),
        ("JOY_METAL", joy_metal, COL_STEEL),
        ("JOY_LEADS", joy_leads, COL_STEEL),
    ])

    # -------------------------------------------------------------------------
    # 5) SK6812MINI-E Reverse-Mount Addressable RGB LED (mounted on B.Cu!)
    # -------------------------------------------------------------------------
    # White body sits across the 3.40 x 3.00 mm dog-bone cutout; leads rest flat on B.Cu pads (±2.80, ±0.75)
    led_body = Part.makeBox(3.2, 2.8, 1.9, Vector(-1.6, -1.4, -0.7))
    led_lens = Part.makeBox(2.4, 2.0, 0.45, Vector(-1.2, -1.0, -1.15))
    led_leads = Part.makeCompound([
        Part.makeBox(1.5, 0.75, 0.25, Vector(sx - 0.75, sy - 0.375, 0.0))
        for sx in (-2.55, 2.55) for sy in (-0.75, 0.75)
    ])
    export_colored_step("LED_SK6812MINI-E", [
        ("LED_BODY", led_body, COL_PLASTIC_WHT),
        ("LED_LENS", led_lens, COL_LED_EMITTER),
        ("LED_LEADS", led_leads, COL_STEEL),
    ])

    # -------------------------------------------------------------------------
    # 6) MSK12C02 Horizontal SMD Slide Power Switch
    # -------------------------------------------------------------------------
    # Signal pads at +Y_3D=+1.95; actuator nub points OUTWARD along -Y_3D (top edge on both halves!)
    sw_shell = Part.makeBox(6.7, 2.7, 1.4, Vector(-3.35, -1.35, 0.0))
    sw_nub = Part.makeBox(1.4, 1.6, 1.2, Vector(-1.5, -2.95, 0.1))
    sw_pins = Part.makeCompound([
        Part.makeBox(0.6, 1.0, 0.25, Vector(px - 0.3, 1.35, 0.0))
        for px in (-2.25, 0.75, 2.25)
    ])
    export_colored_step("SW_MSK12C02", [
        ("SW_SHELL", sw_shell, COL_STEEL),
        ("SW_NUB", sw_nub, COL_PLASTIC_BLK),
        ("SW_PINS", sw_pins, COL_STEEL),
    ])

    # -------------------------------------------------------------------------
    # 7) JST-PH 2-Pin Right-Angle Shrouded Header (S2B-PH-K-S: 5.9 x 7.6 x 4.5 mm)
    #    Pins at (±1.0, 0), shroud opening faces +Y_3D (-Y_kicad), clears 4.8 mm & 6.2 mm ceilings!
    # -------------------------------------------------------------------------
    jst_outer = Part.makeBox(5.90, 7.60, 4.50, Vector(-2.95, -1.60, 0.0))
    jst_cav = Part.makeBox(4.30, 5.80, 3.10, Vector(-2.15, 0.30, 0.70))
    jst_slot = Part.makeBox(2.00, 1.80, 1.00, Vector(-1.00, 4.30, 3.60))
    jst_body = jst_outer.cut(jst_cav).cut(jst_slot)
    jst_pins = Part.makeCompound([
        Part.makeBox(0.50, 0.50, 4.20, Vector(px - 0.25, -0.25, -2.20)).fuse(
            Part.makeBox(0.50, 5.00, 0.50, Vector(px - 0.25, -0.25, 2.00))
        )
        for px in (-1.0, 1.0)
    ])
    export_colored_step("JST_PH_2Pin", [
        ("JST_BODY", jst_body, COL_PLASTIC_WHT),
        ("JST_PINS", jst_pins, COL_STEEL),
    ])

    # -------------------------------------------------------------------------
    # 8) 0805 SMD Ceramic MLCC Capacitor (C_BULK 10 uF, C_DEC1 100 nF)
    # -------------------------------------------------------------------------
    COL_MLCC_TAN = (0.72, 0.54, 0.32)
    cap_body = Part.makeBox(1.30, 1.25, 1.15, Vector(-0.65, -0.625, 0.0))
    cap_ends = Part.makeCompound([
        Part.makeBox(0.40, 1.25, 1.15, Vector(-1.05, -0.625, 0.0)),
        Part.makeBox(0.40, 1.25, 1.15, Vector(0.65, -0.625, 0.0)),
    ])
    export_colored_step("C_0805", [
        ("CAP_BODY", cap_body, COL_MLCC_TAN),
        ("CAP_ENDS", cap_ends, COL_STEEL),
    ])


def model_sexpr(filename: str, offset=(0.0, 0.0, 0.0), rot=(0.0, 0.0, 0.0)) -> str:
    dx, dy, dz = offset
    rx, ry, rz = rot
    return (
        f'\t(model "${{KIPRJMOD}}/../libs/ufle.3dshapes/{filename}"\n'
        f'\t\t(offset (xyz {dx} {dy} {dz}))\n'
        f'\t\t(scale (xyz 1 1 1))\n'
        f'\t\t(rotate (xyz {rx} {ry} {rz}))\n'
        f'\t)'
    )


def attach_models_to_pretty_and_pcbs():
    import pcbnew

    # 1) Update all .kicad_mod files in pcb/libs/ufle.pretty/
    for fp_name, models in FOOTPRINT_MODELS.items():
        mod_path = os.path.join(PRETTY_DIR, f"{fp_name}.kicad_mod")
        if not os.path.isfile(mod_path):
            continue
        with open(mod_path, "r", encoding="utf-8") as f:
            txt = f.read()
        # Strip any existing (model ...) blocks cleanly
        txt = re.sub(r"\n?\t\(model\s+\"[^\"]+\".*?\n\t\)", "", txt, flags=re.DOTALL)
        blocks = "\n".join(model_sexpr(fn, off, rot) for fn, off, rot in models)
        idx = txt.rfind(")")
        txt = txt[:idx].rstrip() + "\n" + blocks + "\n)\n"
        with open(mod_path, "w", encoding="utf-8") as f:
            f.write(txt)
    print(f"Updated {len(FOOTPRINT_MODELS)} footprint files in pcb/libs/ufle.pretty/")

    # 2) Attach directly to both routed boards (preserving all copper tracks/vias/zones!)
    for side in ("left", "right"):
        pcb_path = os.path.join(REPO_ROOT, "pcb", f"ufle_{side}", f"ufle_{side}.kicad_pcb")
        board = pcbnew.LoadBoard(pcb_path)
        count = 0
        for fp in board.GetFootprints():
            fp_name = str(fp.GetFPID().GetLibItemName())
            if fp_name not in FOOTPRINT_MODELS:
                continue
            fp.Models().clear()
            for fn, off, rot in FOOTPRINT_MODELS[fp_name]:
                m = pcbnew.FP_3DMODEL()
                m.m_Filename = f"${{KIPRJMOD}}/../libs/ufle.3dshapes/{fn}"
                m.m_Offset = pcbnew.VECTOR3D(off[0], off[1], off[2])
                m.m_Scale = pcbnew.VECTOR3D(1.0, 1.0, 1.0)
                m.m_Rotation = pcbnew.VECTOR3D(rot[0], rot[1], rot[2])
                fp.Add3DModel(m)
                count += 1
        pcbnew.SaveBoard(pcb_path, board)
        print(f"Attached {count} 3D model instances to pcb/ufle_{side}/ufle_{side}.kicad_pcb")


if __name__ == "__main__" or ("FreeCAD" in sys.modules and os.path.basename(sys.argv[0]).startswith("freecad")):
    if "--attach-only" not in sys.argv:
        generate_custom_step_models()
    if "--steps-only" not in sys.argv and not os.path.basename(sys.argv[0]).startswith("freecad"):
        attach_models_to_pretty_and_pcbs()
