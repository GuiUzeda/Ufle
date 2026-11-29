#!/usr/bin/env python3
"""
Reproducible PrusaSlicer CLI batch slicer for Ufle (MK4S & MK4S MMU3, standard 0.4 mm nozzle).

Creates separated Left and Right build-plate layouts (so both halves can print in parallel
on your MK4S and MK4S MMU3!) and exports ready-to-print `.bgcode` + multi-object `.3mf` files
into `slices/mk4s/` and `slices/mk4s_mmu3/`.

Every bed is exported as a named multi-object `.3mf` with `--gcode-label-objects=firmware` so
native MK4S / Prusa Connect Cancel Object (`M486`) works per part and per keycap!
Top plates include built-in PrusaSlicer `SupportBlocker` volumes along the inner side & back/top
hex grilles so snug cavity supports stay strictly inside the open underside cavity with zero
protrusion into the 0.85 mm hex struts.

Usage:
    python3 generate/slice_prusa.py
"""

import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

for _fc_lib in ("/usr/lib/freecad/lib", "/usr/lib/freecad/lib64"):
    if os.path.isdir(_fc_lib) and _fc_lib not in sys.path:
        sys.path.append(_fc_lib)

import FreeCAD
from FreeCAD import Vector
import Mesh
import Part

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT  = os.path.dirname(SCRIPT_DIR)
CASE_DIR   = os.path.join(REPO_ROOT, "case")
SLICES_DIR = os.path.join(REPO_ROOT, "slices")
PRUSA_DATA = os.path.expanduser("~/.config/PrusaSlicer")

# Standard (non-HF) 0.4 mm nozzle profiles
PRINTERS = {
    "mk4s":      "Original Prusa MK4S 0.4 nozzle",
    "mk4s_mmu3": "Original Prusa MK4S MMU3 0.4 nozzle",
}
FILAMENT_PROFILE = "Generic PLA @MK4S"

# Smooth-bottom plate flags (0.20mm STRUCTURAL base)
# Snug build-plate-only supports strictly inside the hollow top-plate tower cavity,
# paired with native 3MF SupportBlockers along the inner side & back/top hex walls!
PLATE_PRINT_PROFILE = "0.20mm STRUCTURAL @MK4S 0.4"
PLATE_FLAGS = [
    "--bottom-fill-pattern=monotonic",
    "--top-fill-pattern=monotoniclines",
    "--first-layer-height=0.20",
    "--first-layer-extrusion-width=0.48",
    "--only-one-perimeter-first-layer",
    "--elefant-foot-compensation=0.08",
    "--infill-overlap=30%",
    "--first-layer-speed=30",
    "--first-layer-infill-speed=30",
    "--perimeters=3",
    "--fill-density=100%",
    "--fill-pattern=rectilinear",
    "--support-material",
    "--support-material-auto",
    "--support-material-style=snug",
    "--support-material-buildplate-only",
    "--support-material-threshold=40",
    "--support-material-contact-distance=0.20",
    "--support-material-interface-layers=2",
    "--support-material-xy-spacing=80%",
    "--no-dont-support-bridges",
    "--gcode-label-objects=firmware",
    "--brim-width=0",
    "--skirts=1",
    "--skirt-distance=4",
]

# Groove-free smooth-bottom keycap & control-cap flags (0.10mm FAST DETAIL base -> exact 0.20 + 0.10*k Z steps!)
KEYCAP_PRINT_PROFILE = "0.10mm FAST DETAIL @MK4S 0.4"
KEYCAP_FLAGS = [
    "--layer-height=0.10",
    "--first-layer-height=0.20",
    "--first-layer-extrusion-width=0.50",
    "--bottom-fill-pattern=monotonic",
    "--top-fill-pattern=monotoniclines",
    "--only-one-perimeter-first-layer",
    "--elefant-foot-compensation=0.05",
    "--infill-overlap=30%",
    "--first-layer-speed=25",
    "--first-layer-infill-speed=25",
    "--perimeters=3",
    "--fill-density=100%",
    "--fill-pattern=rectilinear",
    "--no-support-material",
    "--gcode-label-objects=firmware",
    "--brim-width=0",
    "--skirts=1",
    "--skirt-distance=4",
]


def resolve_stl(stl_name):
    """Locate an STL across case/{plates,keycaps,controls}/ or case/."""
    for sub in ("plates", "keycaps", "controls", ""):
        p = os.path.join(CASE_DIR, sub, stl_name) if sub else os.path.join(CASE_DIR, stl_name)
        if os.path.isfile(p):
            return p
    raise FileNotFoundError(f"STL not found in {CASE_DIR}: {stl_name}")


def load_mesh_centered(stl_name, rot_z_deg=0.0):
    """Load STL centered in XY at origin with ZMin=0, rotated around Z. Returns (mesh, cx, cy, zmin)."""
    m = Mesh.Mesh(resolve_stl(stl_name))
    bb = m.BoundBox
    cx = (bb.XMin + bb.XMax) / 2.0
    cy = (bb.YMin + bb.YMax) / 2.0
    zmin = bb.ZMin
    m.translate(-cx, -cy, -zmin)
    if abs(rot_z_deg) > 1e-6:
        mat = FreeCAD.Matrix()
        mat.rotateZ(math.radians(rot_z_deg))
        m.transform(mat)
    return m, cx, cy, zmin


def make_hex_wall_blockers(side, max_z=12.0):
    """Return SupportBlocker boxes (in centered top-plate STL coordinates) along the inner side wall
    and back/top wall so snug supports never protrude into the 0.85 mm hex grille openings."""
    # Left tower inner wall X = 64.545 (cavity inner face 63.345..63.545), back wall Y = 49.230 (inner face 47.90..48.23)
    # Inset blocker by ~1.3 mm inside inner wall so PrusaSlicer stops snug supports cleanly with >= +0.4 mm air gap!
    if side == "left":
        b_side = Part.makeBox(3.6, 88.0, max_z, Vector(61.95, -38.0, 0.0))
        b_back = Part.makeBox(21.0, 4.0, max_z, Vector(44.50, 46.40, 0.0))
    else:
        b_side = Part.makeBox(3.6, 88.0, max_z, Vector(-65.55, -38.0, 0.0))
        b_back = Part.makeBox(21.0, 4.0, max_z, Vector(-65.50, 46.40, 0.0))
    return [b_side, b_back]


def write_multi_object_3mf(out_3mf, items):
    """Write a multi-object 3MF with individually named objects positioned on the 250 x 210 mm MK4S bed,
    plus optional PrusaSlicer `SupportBlocker` sub-volumes in `Metadata/Slic3r_PE_model.config`.
    `items`: list of (name, stl_filename, rot_z_deg, tx, ty, blocker_shapes_or_None)."""
    mesh_cache = {}
    obj_xml, build_xml, cfg_objs = [], [], []

    for idx, (name, stl_name, rot_z_deg, tx, ty, blockers) in enumerate(items, start=1):
        cache_key = (stl_name, round(rot_z_deg, 4))
        if cache_key not in mesh_cache:
            m, cx, cy, zmin = load_mesh_centered(stl_name, rot_z_deg=rot_z_deg)
            pts, facets = m.Topology
            v_lines = [f'          <vertex x="{p.x:.4f}" y="{p.y:.4f}" z="{p.z:.4f}"/>' for p in pts]
            t_lines = [f'          <triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in facets]
            mesh_cache[cache_key] = (v_lines, t_lines, len(pts), len(facets), cx, cy, zmin)

        v_lines, t_lines, n_pts, n_facs, cx, cy, zmin = mesh_cache[cache_key]
        all_v = list(v_lines)
        all_t = list(t_lines)
        vol_xml = [
            f'    <volume firstid="0" lastid="{n_facs - 1}">\n'
            f'      <metadata type="volume" key="name" value="{name}"/>\n'
            f'      <metadata type="volume" key="volume_type" value="ModelPart"/>\n'
            f'    </volume>'
        ]

        if blockers:
            bm = Mesh.Mesh()
            for sh in blockers:
                tess = sh.tessellate(0.1)
                bm.addMesh(Mesh.Mesh((tess[0], tess[1])))
            bm.translate(-cx, -cy, -zmin)
            if abs(rot_z_deg) > 1e-6:
                mat = FreeCAD.Matrix()
                mat.rotateZ(math.radians(rot_z_deg))
                bm.transform(mat)
            bpts, bfacs = bm.Topology
            all_v.extend(f'          <vertex x="{p.x:.4f}" y="{p.y:.4f}" z="{p.z:.4f}"/>' for p in bpts)
            all_t.extend(f'          <triangle v1="{a + n_pts}" v2="{b + n_pts}" v3="{c + n_pts}"/>' for a, b, c in bfacs)
            vol_xml.append(
                f'    <volume firstid="{n_facs}" lastid="{n_facs + len(bfacs) - 1}">\n'
                f'      <metadata type="volume" key="name" value="{name}_hex_wall_blocker"/>\n'
                f'      <metadata type="volume" key="volume_type" value="SupportBlocker"/>\n'
                f'    </volume>'
            )

        obj_xml.append(
            f'    <object id="{idx}" name="{name}" type="model">\n'
            f'      <mesh>\n        <vertices>\n' + "\n".join(all_v) + '\n        </vertices>\n'
            f'        <triangles>\n' + "\n".join(all_t) + '\n        </triangles>\n      </mesh>\n    </object>'
        )
        build_xml.append(f'    <item objectid="{idx}" transform="1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} 0"/>')
        cfg_objs.append(
            f'  <object id="{idx}" instances_count="1">\n'
            f'    <metadata type="object" key="name" value="{name}"/>\n'
            + "\n".join(vol_xml) + '\n  </object>'
        )

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        '  <resources>\n' + "\n".join(obj_xml) + '\n  </resources>\n'
        '  <build>\n' + "\n".join(build_xml) + '\n  </build>\n</model>\n'
    )
    cfg_xml = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(cfg_objs) + '\n</config>\n'
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )
    ct_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '</Types>\n'
    )
    with zipfile.ZipFile(out_3mf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct_xml)
        z.writestr("_rels/.rels", rels_xml)
        z.writestr("3D/3dmodel.model", model_xml)
        z.writestr("Metadata/Slic3r_PE_model.config", cfg_xml)


def build_case_bed_3mf(out_3mf, side, bottom_stl, top_stl, include_cover=False):
    """Arrange bottom plate, top plate (with hex-wall SupportBlockers), and optional nice!view cover
    as individually named objects centered at (125, 105) on the 250 x 210 mm MK4S bed."""
    cx, cy = 125.0, 105.0
    shift_y = -10.0 if include_cover else 0.0
    items = [
        (f"bottom_plate_{side}", bottom_stl, 90.0, cx - 59.6, cy + shift_y, None),
        (f"top_plate_{side}",    top_stl,    90.0, cx + 59.6, cy + shift_y, make_hex_wall_blockers(side)),
    ]
    if include_cover:
        items.append(("niceview_cover", "ufle_niceview_cover.stl", 90.0, cx, cy + 74.0, None))
    write_multi_object_3mf(out_3mf, items)


def build_keycap_beds(tmp_dir):
    """Build multi-object 3MF beds centered at (125, 105) for sampler, modular color batches, and control caps."""
    cx, cy = 125.0, 105.0
    pitch = 21.5  # 17.8 mm cap + 3.7 mm gap
    smooth_stl  = "ufle_keycap_ghost_hex.stl"
    bright_stl  = "ufle_keycap_ghost_hex_bright.stl"
    homing_stl  = "ufle_keycap_ghost_hex_homing.stl"
    perf_stl    = "ufle_keycap_ghost_hex_homing_perf.stl"
    center3_stl = "ufle_keycap_ghost_hex_homing_perf_center3.stl"
    island7_stl = "ufle_keycap_ghost_hex_homing_perf_island7.stl"

    beds = []

    # 1. 6-cap 3x2 quick test sampler (all 6 keycap styles individually named for Cancel Object!)
    p_samp = os.path.join(tmp_dir, "ufle_keycap_sampler.3mf")
    write_multi_object_3mf(p_samp, [
        ("standard_040",        smooth_stl,  0.0, cx - 21.5, cy + 11.0, None),
        ("bright_030",          bright_stl,  0.0, cx,        cy + 11.0, None),
        ("homing_hex",          homing_stl,  0.0, cx + 21.5, cy + 11.0, None),
        ("homing_perf",         perf_stl,    0.0, cx - 21.5, cy - 11.0, None),
        ("homing_perf_center3", center3_stl, 0.0, cx,        cy - 11.0, None),
        ("homing_perf_island7", island7_stl, 0.0, cx + 21.5, cy - 11.0, None),
    ])
    beds.append(("ufle_keycap_sampler", p_samp))

    # 1b. 4-cap 2x2 quick extreme-edge test sampler (~17 min: chamfer-bite, edge-breach, XL rosette, 23-cell cluster)
    p_ext = os.path.join(tmp_dir, "ufle_keycap_extreme_sampler.3mf")
    write_multi_object_3mf(p_ext, [
        ("extreme_chamfer_bite", "ufle_keycap_ghost_hex_homing_perf_chamfer.stl",   0.0, cx - 11.2, cy + 11.2, None),
        ("extreme_edge_breach",  "ufle_keycap_ghost_hex_homing_perf_edge.stl",      0.0, cx + 11.2, cy + 11.2, None),
        ("extreme_xl_rosette",   "ufle_keycap_ghost_hex_homing_perf_rosette.stl",   0.0, cx - 11.2, cy - 11.2, None),
        ("extreme_cluster23",    "ufle_keycap_ghost_hex_homing_perf_cluster23.stl", 0.0, cx + 11.2, cy - 11.2, None),
    ])
    beds.append(("ufle_keycap_extreme_sampler", p_ext))

    # Helper for 10 smooth (5x2 back) + 4 homing (4x1 front, 12 mm visual gap)
    def add_combo(job_name, homing_prefix, homing_file):
        items = []
        for r_idx, y in enumerate((cy + 27.0, cy + 5.5)):
            for c_idx in range(5):
                n = r_idx * 5 + c_idx + 1
                items.append((f"smooth_{n:02d}", smooth_stl, 0.0, cx + (c_idx - 2.0) * pitch, y, None))
        for c_idx in range(4):
            items.append((f"{homing_prefix}_{c_idx + 1:02d}", homing_file, 0.0, cx + (c_idx - 1.5) * pitch, cy - 24.5, None))
        p_out = os.path.join(tmp_dir, f"{job_name}.3mf")
        write_multi_object_3mf(p_out, items)
        beds.append((job_name, p_out))

    def add_4x(job_name, prefix, stl_file):
        items = [
            (f"{prefix}_{c_idx + 1:02d}", stl_file, 0.0, cx + (c_idx - 1.5) * pitch, cy, None)
            for c_idx in range(4)
        ]
        p_out = os.path.join(tmp_dir, f"{job_name}.3mf")
        write_multi_object_3mf(p_out, items)
        beds.append((job_name, p_out))

    # 2. Combined 10 smooth + 4 homing color batches (all 4 homing options!)
    add_combo("ufle_keycaps_10smooth_4hex",          "homing_hex",          homing_stl)
    add_combo("ufle_keycaps_10smooth_4perf",         "homing_perf",         perf_stl)
    add_combo("ufle_keycaps_10smooth_4perf_center3", "homing_perf_center3", center3_stl)
    add_combo("ufle_keycaps_10smooth_4perf_island7", "homing_perf_island7", island7_stl)

    # 3. 10x smooth only (5x2)
    items_smooth = []
    for r_idx, y in enumerate((cy + pitch / 2.0, cy - pitch / 2.0)):
        for c_idx in range(5):
            n = r_idx * 5 + c_idx + 1
            items_smooth.append((f"smooth_{n:02d}", smooth_stl, 0.0, cx + (c_idx - 2.0) * pitch, y, None))
    p_smooth = os.path.join(tmp_dir, "ufle_keycaps_10x_smooth.3mf")
    write_multi_object_3mf(p_smooth, items_smooth)
    beds.append(("ufle_keycaps_10x_smooth", p_smooth))

    # 4. 4x homing-only accent color batches (all 4 homing options!)
    add_4x("ufle_keycaps_4x_homing_hex",          "homing_hex",          homing_stl)
    add_4x("ufle_keycaps_4x_homing_perf",         "homing_perf",         perf_stl)
    add_4x("ufle_keycaps_4x_homing_perf_center3", "homing_perf_center3", center3_stl)
    add_4x("ufle_keycaps_4x_homing_perf_island7", "homing_perf_island7", island7_stl)

    # 5. Controls caps (EC11 knob + 5-way cap) if present
    knob_p = os.path.join(CASE_DIR, "controls", "ufle_ec11_knob.stl")
    cap5_p = os.path.join(CASE_DIR, "controls", "ufle_5way_cap.stl")
    if os.path.exists(knob_p) and os.path.exists(cap5_p):
        p_ctrl = os.path.join(tmp_dir, "ufle_controls_caps.3mf")
        write_multi_object_3mf(p_ctrl, [
            ("ec11_knob", "ufle_ec11_knob.stl", 0.0, cx - 12.0, cy, None),
            ("5way_cap",  "ufle_5way_cap.stl",  0.0, cx + 12.0, cy, None),
        ])
        beds.append(("ufle_controls_caps", p_ctrl))

    return beds


def extract_bgcode_stats(bgcode_path):
    """Read ASCII metadata block embedded in Prusa binary G-code (.bgcode) for print time & filament."""
    raw = open(bgcode_path, "rb").read(65536)
    text = raw.decode("latin1", errors="ignore")
    t_match = re.search(r"estimated printing time \(normal mode\)=([^\n\r]+)", text)
    g_match = re.search(r"filament used \[g\]=([^\n\r]+)", text)
    est_time = t_match.group(1).strip() if t_match else "?"
    est_g = g_match.group(1).strip() if g_match else "?"
    return est_time, est_g


def slice_bed(bed_3mf, job_name, print_profile, extra_flags):
    for printer_key, printer_profile in PRINTERS.items():
        out_dir = os.path.join(SLICES_DIR, printer_key)
        os.makedirs(out_dir, exist_ok=True)
        out_bgcode = os.path.join(out_dir, f"{job_name}_{printer_key}.bgcode")
        out_3mf    = os.path.join(out_dir, f"{job_name}_{printer_key}.3mf")

        base_cmd = [
            "prusa-slicer",
            "--datadir", PRUSA_DATA,
            "--printer-profile", printer_profile,
            "--print-profile", print_profile,
            "--material-profile", FILAMENT_PROFILE,
        ] + extra_flags

        # 1. Export ready-to-print binary G-code (.bgcode)
        res = subprocess.run(base_cmd + ["--export-gcode", "--output", out_bgcode, bed_3mf],
                             capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"Slicing failed for {job_name} ({printer_key}):\n{res.stderr}\n{res.stdout}")

        # 2. Preserve our clean multi-object .3mf (with named parts & SupportBlockers)
        shutil.copy2(bed_3mf, out_3mf)

        est_time, est_g = extract_bgcode_stats(out_bgcode)
        print(f"  [{printer_key:9s}] {os.path.relpath(out_bgcode, REPO_ROOT):56s} | time={est_time:10s} | PLA={est_g} g")


def main():
    os.makedirs(SLICES_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        jobs = []

        # 1. Left & Right Case — No Display
        for side in ("left", "right"):
            p_nd = os.path.join(tmp, f"{side}_case_nodisplay.3mf")
            build_case_bed_3mf(p_nd, side, f"ufle_honeycomb_plate_{side}.stl", f"ufle_top_plate_nodisplay_{side}.stl")
            jobs.append((f"ufle_{side}_case_nodisplay", p_nd, PLATE_PRINT_PROFILE, PLATE_FLAGS))

        # 2. Left & Right Case — Dual nice!view + Controls + Cover
        for side in ("left", "right"):
            p_nv = os.path.join(tmp, f"{side}_case_niceview_controls.3mf")
            build_case_bed_3mf(p_nv, side, f"ufle_honeycomb_plate_{side}.stl", f"ufle_top_plate_niceview_controls_{side}.stl", include_cover=True)
            jobs.append((f"ufle_{side}_case_niceview_controls", p_nv, PLATE_PRINT_PROFILE, PLATE_FLAGS))

        # 3. Keycap sampler, modular color batches, & controls caps
        for job_name, path_3mf in build_keycap_beds(tmp):
            jobs.append((job_name, path_3mf, KEYCAP_PRINT_PROFILE, KEYCAP_FLAGS))

        for job_name, bed_3mf, print_profile, flags in jobs:
            print(f"=== Slicing {job_name} ===")
            slice_bed(bed_3mf, job_name, print_profile, flags)


if __name__ == "__main__":
    main()
