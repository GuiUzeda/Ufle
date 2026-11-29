#!/usr/bin/env python3
"""
Full 3D mechanical + electrical assembly generator & photorealistic studio renderer for the Ufle split keyboard.

Combines:
  - Populated left & right 3D PCBs (pcb/3d/ufle_{left,right}_pcb.glb exported from KiCad 10)
  - 3D-printed bottom honeycomb plates (case/ufle_honeycomb_plate_{left,right}.stl)
  - 3D-printed top switch plates w/ dual nice!view + controls (case/ufle_top_plate_niceview_controls_{left,right}.stl)
  - 2x 3D-printed honeycomb nice!view retaining covers (case/ufle_niceview_cover.stl)
  - 58x Ghost-Hex Choc V1 keycaps (standard + homing hex on F/J/thumbs from case/ufle_keycap_ghost_hex*.stl)
  - 14x stainless M2 socket-head fasteners (10 case mounting screws + 4 nice!view cover screws)

Outputs:
  - pcb/3d/ufle_full_assembly.glb  (complete interactive full-color 3D assembly of both halves)
  - High-res Cycles renders (hero 3/4, overhead top, underside bottom, exploded vertical stackup)

Usage:
    /usr/bin/blender --background --python generate/generate_3d_assembly.py -- [--out-dir <dir>] [--samples 64]
"""

import math
import os
import sys

import bpy
import mathutils

# Parse CLI args after "--"
argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
CASE_DIR = os.path.join(REPO_ROOT, "case")
PCB3D_DIR = os.path.join(REPO_ROOT, "pcb", "3d")

OUT_DIR = PCB3D_DIR
SAMPLES = 48
SKIP_RENDER = False
for i, arg in enumerate(argv):
    if arg == "--out-dir" and i + 1 < len(argv):
        OUT_DIR = argv[i + 1]
    elif arg == "--samples" and i + 1 < len(argv):
        SAMPLES = int(argv[i + 1])
    elif arg == "--no-render":
        SKIP_RENDER = True

os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(PCB3D_DIR, exist_ok=True)

# =============================================================================
# EXACT SYNCHRONIZED GEOMETRY (matches generate_pcb.py & generate_top_plate.py)
# =============================================================================
MM = 0.001  # 1 mm = 0.001 Blender meters (matches KiCad GLB scale)

_CX = (-139.82 + -1.55) / 2.0   # -70.685 mm
_CY = (-105.80 + 7.34) / 2.0    # -49.230 mm

# Z stackup (mm above table surface Z=0)
Z_BOT_PLATE = 0.00
Z_PCB_BOT   = 3.40   # Bottom plate standoff top (1.60 plate + 1.80 gap)
Z_PCB_TOP   = 5.00   # PCB F.Cu surface (3.40 + 1.60 mm FR4)
Z_TOP_PLATE = 5.00   # Top plate Z=0 rests flush on PCB F.Cu
Z_NV_COVER  = 5.00 + 11.30  # Top face of bolted-on nice!view cover (NV_DECK_Z 10.10 + 1.20)
Z_KEYCAP    = 5.00 + 8.00 + 1.80  # Top typing face of keycap seated on 8.0 mm Choc V1 stem

TOWER_XC_L  = 54.855
NV_COVER_YC = 19.065
NV_PEG_XOFF = 6.78
NV_M2_Y     = -8.21
CTRL_XC_L   = -15.85 - _CX   # +54.835 mm (left EC11 / mirrored right ALPS 5-way)
CTRL_YC     = -69.95 - _CY   # -20.720 mm
JBAT_YC     = -50.20 - _CY   # -0.970 mm (J2 right-angle S2B-PH-K-S battery header)

LEFT_SWITCHES_DXF = [
    (0, 0, -130.29, -9.42, 0.0),   (0, 1, -111.24, -9.42, 0.0),
    (0, 2, -92.19, -4.66, 0.0),    (0, 3, -73.14, -2.19, 0.0),
    (0, 4, -54.09, -4.66, 0.0),    (0, 5, -35.04, -6.95, 0.0),
    (1, 0, -130.29, -28.47, 0.0),  (1, 1, -111.24, -28.47, 0.0),
    (1, 2, -92.19, -23.71, 0.0),   (1, 3, -73.14, -21.24, 0.0),
    (1, 4, -54.09, -23.71, 0.0),   (1, 5, -35.04, -26.00, 0.0),
    (2, 0, -130.29, -47.52, 0.0),  (2, 1, -111.24, -47.52, 0.0),
    (2, 2, -92.19, -42.76, 0.0),   (2, 3, -73.14, -40.29, 0.0),
    (2, 4, -54.09, -42.76, 0.0),   (2, 5, -35.04, -45.05, 0.0),
    (3, 0, -130.29, -66.57, 0.0),  (3, 1, -111.24, -66.57, 0.0),
    (3, 2, -92.19, -61.81, 0.0),   (3, 3, -73.14, -59.34, 0.0),
    (3, 4, -54.09, -61.81, 0.0),   (3, 5, -35.04, -64.10, 0.0),
    (4, 1, -92.19, -80.86, 0.0),   (4, 2, -73.14, -78.39, 0.0),
    (4, 3, -54.09, -80.86, 0.0),   (4, 4, -33.54, -85.25, -15.0),
    (4, 5, -14.02, -93.32, -30.0),
]

RIGHT_SWITCHES_DXF = [
    (r, 5 - c, -x, y, -rot) for (r, c, x, y, rot) in LEFT_SWITCHES_DXF
]

LEFT_MOUNT_HOLES_DXF = [
    (-120.77, -18.95),
    (-120.77, -57.05),
    (-64.25, -68.86),
    (-43.88, -16.47),
    (-20.34, -81.00),
]


def make_material(name, base_color, roughness=0.45, metallic=0.0, coat=0.0, subsurf=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
    if "Subsurface Weight" in bsdf.inputs and subsurf > 0:
        bsdf.inputs["Subsurface Weight"].default_value = subsurf
        if "Subsurface Scale" in bsdf.inputs:
            bsdf.inputs["Subsurface Scale"].default_value = 0.002
    return mat


def import_stl(filepath, name, material):
    before = set(bpy.data.objects)
    bpy.ops.wm.stl_import(filepath=filepath, global_scale=1.0)
    added = [o for o in bpy.data.objects if o not in before]
    obj = added[0]
    obj.name = name
    # Bake mm -> m directly into mesh vertices so instanced copies & GLB export have exact (1,1,1) scale!
    obj.data.transform(mathutils.Matrix.Scale(MM, 4))
    obj.data.update()
    obj.scale = (1.0, 1.0, 1.0)
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def import_pcb_glb(filepath, parent_empty, dx_mm, dy_mm, dz_mm):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=filepath)
    added = [o for o in bpy.data.objects if o not in before]
    # Wrap top-level imported roots under a transform empty
    pcb_root = bpy.data.objects.new(f"{parent_empty.name}_PCB", None)
    bpy.context.scene.collection.objects.link(pcb_root)
    pcb_root.parent = parent_empty
    pcb_root.location = (dx_mm * MM, dy_mm * MM, dz_mm * MM)
    for o in added:
        if o.parent is None:
            o.parent = pcb_root
    return pcb_root


def add_m2_screw(name, parent, x_mm, y_mm, z_top_mm, mat_steel, head_d=3.6, head_h=1.4, shaft_len=4.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=(head_d / 2.0) * MM, depth=head_h * MM)
    head = bpy.context.active_object
    head.name = name
    head.location = (x_mm * MM, y_mm * MM, (z_top_mm - head_h / 2.0) * MM)
    head.data.materials.append(mat_steel)
    head.parent = parent
    return head


def add_lipo_battery(side, parent, xc, mats):
    """Build realistic 3.7 V 401230 (4x12x30 mm, 150 mAh) LiPo battery + right-angle JST-PH plug & leads."""
    grp = bpy.data.objects.new(f"LiPo_Battery_{side}", None)
    bpy.context.scene.collection.objects.link(grp)
    grp.parent = parent
    grp.location = (0.0, 0.0, Z_PCB_TOP * MM)

    def add_box(name, cx, cy, cz, sx, sy, sz, mat):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx * MM, cy * MM, cz * MM))
        o = bpy.context.active_object
        o.name = name
        o.scale = (sx * MM, sy * MM, sz * MM)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat)
        o.parent = grp
        return o

    # 1) Silver aluminum-foil 401230 LiPo pouch (12.0 x 28.0 x 4.0 mm) inside under-nice!view bay
    #    Rests at Z = +1.80..+5.80 mm above F.Cu: clears inverted SuperMini USB-C (+1.56 mm) by +0.24 mm
    #    and clears the 6.20 mm top-plate ceiling (+0.40 mm) & 7.00 mm nice!view PCB (+1.20 mm)!
    add_box(f"LiPo_Pouch_{side}", xc, 27.5, 3.80, 12.0, 28.0, 4.0, mats["lipo_foil"])

    # 2) Amber Kapton protection-circuit tape collar at bottom end (Y = +11.2..+13.6 mm)
    add_box(f"LiPo_Kapton_{side}", xc, 12.4, 3.75, 11.8, 2.4, 3.8, mats["kapton"])

    # 3) White JST-PH 2-pin female battery plug mated horizontally into sideways S2B-PH-K-S J2
    #    Left J2 pins at xc - 5.50 (opening faces +X); Right J2 pins at xc + 5.50 (opening faces -X)
    sgn = 1.0 if side == "left" else -1.0
    plug_x = xc + sgn * 1.40
    add_box(f"LiPo_JSTPlug_{side}", plug_x, JBAT_YC, 2.25, 4.2, 5.2, 3.6, mats["jst_white"])

    # 4) Red (BAT+) & Black (GND) insulated leads routed neatly around J1 into the LiPo Kapton end
    wire_x = xc + sgn * 4.50
    for lbl, dy_pin, dx_lane, mat_key in [("Red", -1.0, 0.0, "wire_red"), ("Blk", 1.0, 1.0, "wire_black")]:
        wx = wire_x + sgn * dx_lane
        py = JBAT_YC + sgn * dy_pin
        # Short horizontal exit from right-angle plug into side channel
        add_box(f"LiPo_WireExit{lbl}_{side}", (plug_x + sgn * 2.1 + wx) * 0.5, py, 2.25,
                abs(wx - (plug_x + sgn * 2.1)) + 0.8, 0.85, 0.85, mats[mat_key])
        # North run alongside J1 to LiPo Kapton collar (Y = py .. +11.5)
        add_box(f"LiPo_WireRun{lbl}_{side}", wx, (py + 11.5) * 0.5, 2.80, 0.85, abs(11.5 - py), 0.85, mats[mat_key])

    return grp


def build_half(side, mats, keycap_meshes):
    """Build one complete Ufle half centered at (0,0) in XY, Z=0 at bottom of bottom plate."""
    half = bpy.data.objects.new(f"Ufle_{side.capitalize()}", None)
    bpy.context.scene.collection.objects.link(half)

    # 1) Bottom honeycomb plate
    bot_plate = import_stl(
        os.path.join(CASE_DIR, "plates", f"ufle_honeycomb_plate_{side}.stl"),
        f"BottomPlate_{side}",
        mats["plate_black"],
    )
    bot_plate.parent = half
    bot_plate.location = (0.0, 0.0, Z_BOT_PLATE * MM)

    # 2) Populated 3D PCB (exact coordinate shift from KiCad GLB into centered plate frame)
    dx_pcb = -(150.0 + _CX) if side == "left" else -(10.0 - _CX)  # -79.315 left, -80.685 right
    dy_pcb = -(_CY - 20.0)                                        # +69.230
    pcb_root = import_pcb_glb(
        os.path.join(PCB3D_DIR, f"ufle_{side}_pcb.glb"),
        half,
        dx_pcb,
        dy_pcb,
        Z_PCB_BOT,
    )

    # 3) Top switch plate (dual nice!view + controls)
    top_plate = import_stl(
        os.path.join(CASE_DIR, "plates", f"ufle_top_plate_niceview_controls_{side}.stl"),
        f"TopPlate_{side}",
        mats["plate_charcoal"],
    )
    top_plate.parent = half
    top_plate.location = (0.0, 0.0, Z_TOP_PLATE * MM)

    # 4) Honeycomb nice!view retaining cover (printed top-face-down -> flip 180 deg around Y!)
    nv_cover = import_stl(
        os.path.join(CASE_DIR, "plates", "ufle_niceview_cover.stl"),
        f"NiceViewCover_{side}",
        mats["plate_black"],
    )
    nv_cover.parent = half
    xc = TOWER_XC_L if side == "left" else -TOWER_XC_L
    nv_cover.location = (xc * MM, NV_COVER_YC * MM, Z_NV_COVER * MM)
    nv_cover.rotation_euler = (0.0, math.pi, 0.0)

    # 5) Under-nice!view 3.7 V LiPo Battery (501535 pouch + Kapton PCB + JST-PH plug & leads)
    battery = add_lipo_battery(side, half, xc, mats)

    # 6) Printable Control Cap (Left: EC11 fluted Ghost-Hex knob; Right: ALPS SKRHAAE010 5-way cap)
    ctrl_x = CTRL_XC_L if side == "left" else -CTRL_XC_L
    if side == "left":
        ctrl_cap = import_stl(
            os.path.join(CASE_DIR, "controls", "ufle_ec11_knob.stl"),
            "EC11_Knob_left",
            mats["cap_slate"],
        )
        ctrl_cap.parent = half
        ctrl_cap.location = (ctrl_x * MM, CTRL_YC * MM, (Z_PCB_TOP + 9.00) * MM)
    else:
        ctrl_cap = import_stl(
            os.path.join(CASE_DIR, "controls", "ufle_5way_cap.stl"),
            "Joy5Way_Cap_right",
            mats["cap_slate"],
        )
        ctrl_cap.parent = half
        ctrl_cap.location = (ctrl_x * MM, CTRL_YC * MM, (Z_PCB_TOP + 1.90) * MM)

    # 7) All 29 Ghost-Hex Choc V1 keycaps (instanced meshes for compact GLB!)
    caps_group = bpy.data.objects.new(f"Keycaps_{side}", None)
    bpy.context.scene.collection.objects.link(caps_group)
    caps_group.parent = half

    switches = LEFT_SWITCHES_DXF if side == "left" else RIGHT_SWITCHES_DXF
    cx_shift = _CX if side == "left" else -_CX

    for r, c, x_dxf, y_dxf, rot_deg in switches:
        px = x_dxf - cx_shift
        py = y_dxf - _CY

        # Homing hex keycaps on F (left 2,4), J (right 2,1), and primary thumbs
        is_homing = (side == "left" and (r, c) in ((2, 4), (4, 4))) or (
            side == "right" and (r, c) in ((2, 1), (4, 1))
        )
        # Subtle two-tone styling: crisp frosted-white alphas + slate-grey outer mods & thumbs
        is_mod = (
            r == 0
            or r == 4
            or (side == "left" and c == 0)
            or (side == "right" and c == 5)
        )
        if is_homing:
            mesh_data = keycap_meshes["homing_mod" if is_mod else "homing_alpha"]
        else:
            mesh_data = keycap_meshes["std_mod" if is_mod else "std_alpha"]

        cap = bpy.data.objects.new(f"Keycap_{side}_R{r}C{c}", mesh_data)
        bpy.context.scene.collection.objects.link(cap)
        cap.parent = caps_group
        cap.location = (px * MM, py * MM, Z_KEYCAP * MM)
        # Flip 180° around X so typing surface is on top, then rotate around Z to match switch angle
        # Note: KiCad switch rotation is CCW in Y-down -> CW in Y-up -> actually verify sign:
        # In LEFT_SWITCHES_DXF, (4,4) at (-33.54,-85.25) has rot=-15°, (4,5) at (-14.02,-93.32) has rot=-30°.
        # Thumb arc curves DOWN-RIGHT as X increases -> tangent tilts clockwise (-15°, -30° around +Z in Y-up!).
        cap.rotation_mode = "XYZ"
        cap.rotation_euler = (math.pi, 0.0, math.radians(rot_deg))

    # 6) M2 stainless steel socket-head screws (5 case screws + 2 nice!view cover screws)
    screws_group = bpy.data.objects.new(f"Screws_{side}", None)
    bpy.context.scene.collection.objects.link(screws_group)
    screws_group.parent = half
    for idx, (hx_dxf, hy_dxf) in enumerate(LEFT_MOUNT_HOLES_DXF, 1):
        hx = (hx_dxf - _CX) if side == "left" else (-hx_dxf + _CX)
        hy = hy_dxf - _CY
        add_m2_screw(f"M2_Case_{side}_{idx}", screws_group, hx, hy, Z_TOP_PLATE + 2.20, mats["steel"])
    for sx_idx, sx in enumerate((-1.0, 1.0), 1):
        add_m2_screw(
            f"M2_NV_{side}_{sx_idx}",
            screws_group,
            xc + sx * NV_PEG_XOFF,
            NV_M2_Y,
            Z_NV_COVER + 0.35,
            mats["steel"],
            head_d=3.0,
            head_h=0.9,
        )

    return {
        "root": half,
        "bot_plate": bot_plate,
        "pcb": pcb_root,
        "battery": battery,
        "top_plate": top_plate,
        "nv_cover": nv_cover,
        "ctrl_cap": ctrl_cap,
        "caps": caps_group,
        "screws": screws_group,
    }


def setup_studio_scene():
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.035
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 960
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.view_settings.exposure = -0.75

    # Soft studio world gradient (subtle cool neutral grey so white keycaps pop!)
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.48, 0.51, 0.56, 1.0)
    bg.inputs["Strength"].default_value = 0.45

    # Clean matte studio cyclorama floor slightly below Z=0 (will hide during bottom render!)
    bpy.ops.mesh.primitive_plane_add(size=2.5, location=(0.0, 0.0, -0.0002))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor_mat = make_material("FloorMat", (0.58, 0.61, 0.66), roughness=0.72)
    floor.data.materials.append(floor_mat)

    # 3-point softbox area lighting
    def add_area_light(name, loc, rot_deg, energy, size_x, size_y, color=(1.0, 1.0, 1.0)):
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.shape = "RECTANGLE"
        ldata.size = size_x
        ldata.size_y = size_y
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        scene.collection.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lobj

    # Key softbox (front-left high, warm white)
    add_area_light("KeyLight", (-0.34, -0.32, 0.44), (42, 0, -40), 22.0, 0.45, 0.35, (1.0, 0.98, 0.95))
    # Fill softbox (right side, cool studio blue-white)
    add_area_light("FillLight", (0.42, -0.18, 0.30), (58, 0, 62), 11.0, 0.50, 0.35, (0.90, 0.95, 1.0))
    # Rim/back light (behind top edge to pop honeycomb edges & keycap chamfers)
    add_area_light("RimLight", (0.0, 0.38, 0.24), (-58, 0, 0), 14.0, 0.65, 0.22, (0.98, 0.99, 1.0))
    # Subtle underside bounce light (enabled only for bottom render)
    under = add_area_light("UnderLight", (0.0, -0.22, -0.38), (150, 0, 0), 18.0, 0.60, 0.40, (1.0, 0.99, 0.97))
    under.hide_render = True

    # Camera
    cam_data = bpy.data.cameras.new("StudioCam")
    cam_data.lens = 62.0
    cam = bpy.data.objects.new("StudioCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    return floor, under, cam


def aim_camera(cam, eye, target, lens=62.0):
    cam.data.lens = lens
    cam.location = mathutils.Vector(eye)
    direction = mathutils.Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Realistic materials (deep matte-obsidian plates + crisp frosted-white & slate-navy keycaps)
    mats = {
        "plate_black":    make_material("PLA_MatteBlack",    (0.032, 0.036, 0.042), roughness=0.44, coat=0.06),
        "plate_charcoal": make_material("PLA_MatteCharcoal", (0.052, 0.058, 0.068), roughness=0.42, coat=0.08),
        "cap_white":      make_material("Keycap_GhostWhite", (0.86, 0.88, 0.90),    roughness=0.30, coat=0.14),
        "cap_slate":      make_material("Keycap_GhostSlate", (0.14, 0.18, 0.24),    roughness=0.34, coat=0.10),
        "steel":          make_material("StainlessSteel",    (0.80, 0.82, 0.84),    roughness=0.20, metallic=0.95),
        "lipo_foil":      make_material("LiPo_SilverFoil",   (0.76, 0.78, 0.81),    roughness=0.28, metallic=0.88),
        "kapton":         make_material("LiPo_KaptonAmber",  (0.78, 0.44, 0.04),    roughness=0.25, coat=0.30),
        "jst_white":      make_material("JST_NylonWhite",    (0.92, 0.91, 0.87),    roughness=0.45),
        "wire_red":       make_material("Wire_Red",          (0.72, 0.06, 0.06),    roughness=0.40),
        "wire_black":     make_material("Wire_Black",        (0.04, 0.04, 0.05),    roughness=0.40),
    }

    # Preload 2 base keycap STLs and duplicate mesh datablocks with alpha/mod materials (fast + compact GLB)
    def load_cap_mesh(stl_name, mesh_name, mat):
        obj = import_stl(os.path.join(CASE_DIR, "keycaps", stl_name), f"_tmp_{mesh_name}", mat)
        mesh = obj.data
        mesh.name = mesh_name
        bpy.data.objects.remove(obj, do_unlink=True)
        return mesh

    keycap_meshes = {
        "std_alpha":    load_cap_mesh("ufle_keycap_ghost_hex.stl",        "KeycapStdAlpha",   mats["cap_white"]),
        "std_mod":      load_cap_mesh("ufle_keycap_ghost_hex.stl",        "KeycapStdMod",     mats["cap_slate"]),
        "homing_alpha": load_cap_mesh("ufle_keycap_ghost_hex_homing.stl", "KeycapHomeAlpha",  mats["cap_white"]),
        "homing_mod":   load_cap_mesh("ufle_keycap_ghost_hex_homing.stl", "KeycapHomeMod",    mats["cap_slate"]),
    }

    # Build left & right halves and place them in natural ergonomic split pose (+-82 mm, +-8° splay)
    left = build_half("left", mats, keycap_meshes)
    right = build_half("right", mats, keycap_meshes)

    SPLIT_X = 84.0 * MM
    SPLAY_RAD = math.radians(8.0)
    left["root"].location = (-SPLIT_X, 0.0, 0.0)
    left["root"].rotation_euler = (0.0, 0.0, -SPLAY_RAD)
    right["root"].location = (SPLIT_X, 0.0, 0.0)
    right["root"].rotation_euler = (0.0, 0.0, SPLAY_RAD)

    # Export complete interactive 3D assembly GLB BEFORE adding studio floor/lights/camera!
    glb_out = os.path.join(PCB3D_DIR, "ufle_full_assembly.glb")
    bpy.ops.export_scene.gltf(
        filepath=glb_out,
        export_format="GLB",
        use_selection=False,
        export_materials="EXPORT",
        export_yup=True,
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
    )
    print(f"Exported full 3D assembly GLB: {glb_out} ({os.path.getsize(glb_out) / (1024*1024):.1f} MB)", flush=True)

    if SKIP_RENDER:
        return

    # Set up studio lighting & camera and render 4 inspection views
    floor, under, cam = setup_studio_scene()
    scene = bpy.context.scene

    # 1) Hero front 3/4 view (full uncropped both halves assembled)
    aim_camera(cam, eye=(0.0, -0.44, 0.32), target=(0.0, -0.005, 0.008), lens=50.0)
    scene.render.filepath = os.path.join(OUT_DIR, "ufle_assembled_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2) Clean overhead top-down architectural view (full uncropped both halves)
    aim_camera(cam, eye=(0.0, -0.002, 0.56), target=(0.0, 0.0, 0.008), lens=54.0)
    scene.render.filepath = os.path.join(OUT_DIR, "ufle_assembled_top.png")
    bpy.ops.render.render(write_still=True)

    # 3) Bottom 3/4 underside view (full uncropped, shows honeycomb + SuperMini clearance!)
    floor.hide_render = True
    under.hide_render = False
    aim_camera(cam, eye=(0.0, -0.42, -0.34), target=(0.0, 0.0, 0.002), lens=50.0)
    scene.render.filepath = os.path.join(OUT_DIR, "ufle_assembled_bottom.png")
    bpy.ops.render.render(write_still=True)
    floor.hide_render = False
    under.hide_render = True

    # 4) Exploded vertical stackup of Left half (shows every layer cleanly separated in Z!)
    right["root"].hide_render = True
    for o in right["root"].children_recursive:
        o.hide_render = True
    left["root"].location = (0.0, 0.0, 0.0)
    left["root"].rotation_euler = (0.0, 0.0, 0.0)
    left["bot_plate"].location.z = 0.0 * MM
    left["pcb"].location.z       = 16.0 * MM
    left["battery"].location.z   = 29.0 * MM
    left["top_plate"].location.z = 42.0 * MM
    left["nv_cover"].location.z  = 64.0 * MM
    left["ctrl_cap"].location.z  = 66.0 * MM
    left["caps"].location.z      = 60.0 * MM
    left["screws"].location.z    = 58.0 * MM

    aim_camera(cam, eye=(0.17, -0.27, 0.175), target=(0.002, -0.004, 0.036), lens=56.0)
    scene.render.filepath = os.path.join(OUT_DIR, "ufle_assembled_exploded.png")
    bpy.ops.render.render(write_still=True)
    print("All 4 full-assembly renders completed!")


if __name__ == "__main__":
    main()
