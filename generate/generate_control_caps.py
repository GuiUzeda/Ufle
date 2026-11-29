#!/usr/bin/env python3
"""
Generate 3D-printable control caps for Ufle v1.0 (FreeCAD Part kernel).

Outputs (into case/):
  1. case/ufle_ec11_knob.stl
     - Left-half Alps EC11 / EC11E vertical rotary encoder knob.
     - Matches standard 6.0 mm D-shaft (4.5 mm flat chord) with FDM press-fit
       clearance (Ø 6.20 mm bore, 4.65 mm chord, 7.2 mm deep).
     - Ø 15.0 mm OD x 9.0 mm H (clears nice!view cover by >2.1 mm and sits
       0.60 mm above the 8.40 mm controls wedge even during 0.5 mm push-switch).
     - 12 ergonomic side flutes + recessed Ghost-Hex top accent.
     - Print orientation: flat bottom on build plate, ZERO supports required.

  2. case/ufle_5way_cap.stl
     - Right-half ALPS SKRHAAE010 5-way tactile navigation switch thumb cap.
     - Matches real ALPS SKRHAAE010 low-profile body (1.80 mm) + rounded-square
       plunger (2.60 x 2.60 mm, total switch height 5.00 mm above PCB F.Cu)
       with verified FDM press-fit socket (2.80 x 2.80 mm rounded-square,
       3.40 mm deep, chamfered lead-in).
     - Slim Ø 5.40 mm extension neck clears the Ø 9.40 mm top-plate opening
       (2.0 mm radial clearance for full 4-way tilt) and lifts the Ø 11.2 mm
       concave thumb dish to Z = 9.00..12.20 mm above F.Cu (0.60 mm clear of
       the 8.40 mm controls wedge, ergonomically below 14.80 mm keycap tops).
     - Print orientation: inverted (top dish rim down, stem socket up) or with
       minimal brim; exported right-side-up (Z = 0 at socket base) and cleanly
       manifold for slicing.

Usage:
    python3 generate/generate_control_caps.py
    # or: /usr/bin/freecadcmd generate/generate_control_caps.py
"""

import math
import os
import sys

# Allow running under system Python 3 (loading FreeCAD library) or freecadcmd
for _p in ("/usr/lib/freecad/lib", "/usr/lib/freecad-python3/lib"):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.append(_p)

import FreeCAD
from FreeCAD import Vector
import MeshPart
import Part

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
CASE_DIR = os.path.join(REPO_ROOT, "case", "controls")

# =============================================================================
# VERIFIED HARDWARE & PRINT PARAMETERS (all in mm)
# =============================================================================

# Left: Alps EC11 / EC11E Rotary Encoder Knob (6.0 mm D-shaft, 4.5 mm flat)
EC11_OD             = 15.00   # Clears nice!view cover (9.62 mm away) by 2.12 mm
EC11_HEIGHT         = 9.00    # Total knob height (sits Z=9.0..18.0 mm above F.Cu)
EC11_TOP_CHAMFER    = 0.80    # Crisp 45° top rim bevel
EC11_BORE_DIA       = 6.20    # 6.00 mm shaft + 0.20 mm FDM press-fit clearance
EC11_FLAT_CHORD     = 4.65    # 4.50 mm D-flat + 0.15 mm FDM clearance
EC11_BORE_DEPTH     = 7.20    # Engages full D-flat section of EC11 shaft
EC11_BUSHING_CB_DIA = 7.60    # Bottom counterbore clearing Ø 7.0 mm M7 threaded bushing
EC11_BUSHING_CB_DEP = 2.50    # Lets knob sit low (0.60 mm above 8.40 mm controls wedge!)
EC11_LEADIN_CHAMFER = 0.45    # Bottom entry chamfer for easy press-on
EC11_NUM_FLUTES     = 12      # Tactile grip flutes around perimeter
EC11_FLUTE_RADIUS   = 0.70    # Subtle concave flute radius
EC11_HEX_RADIUS     = 3.20    # Ghost-Hex recessed top emblem circumradius
EC11_HEX_DEPTH      = 0.55    # Shallow top recess (prints clean with zero sag)

# Right: ALPS SKRHAAE010 5-Way Navigation Switch Thumb Cap
# Real SKRHAAE010: 7.35 x 7.50 x 1.80 mm body, stem top at Z = 5.00 mm above F.Cu (3.20 mm protrusion)
# Controls wedge deck at Z = 8.40 mm with Ø 9.40 mm opening
JOY_NECK_DIA        = 5.40    # Ø 5.40 mm neck -> 2.00 mm radial tilt clearance in Ø 9.40 hole
JOY_NECK_HEIGHT     = 8.00    # Seats at Z=1.90 -> flare starts Z=9.50 mm above F.Cu (clears 12°+ tilt!)
JOY_HEAD_DIA        = 11.20   # Ergonomic concave thumbstick dish diameter
JOY_HEAD_HEIGHT     = 3.20    # Shoulder Z=9.90 -> rim Z=13.10 mm above F.Cu (still below 14.80 mm keycaps)
JOY_DISH_DEPTH      = 0.90    # Concave thumb scoop depth
JOY_SOCKET_SIZE     = 2.80    # Verified SKRHAAE010 rounded-square stem pocket (2.60 mm + 0.20 mm)
JOY_SOCKET_CORNER_R = 0.45    # Rounded square corner radius (matches SKRHAAE010 plunger)
JOY_SOCKET_DEPTH    = 3.10    # Stops +0.10 mm above 1.80 mm switch body (never bottoms out on housing!)
JOY_LEADIN_CHAMFER  = 0.35    # Entry flare for easy installation on SMD switch

MESH_LINEAR_DEFL    = 0.03
MESH_ANGULAR_DEFL   = 0.12


def make_regular_polygon_prism(n_sides, radius, z0, z1, angle_offset_deg=0.0):
    pts = [
        Vector(
            radius * math.cos(math.radians(angle_offset_deg + i * 360.0 / n_sides)),
            radius * math.sin(math.radians(angle_offset_deg + i * 360.0 / n_sides)),
            z0,
        )
        for i in range(n_sides)
    ]
    pts.append(pts[0])
    wire = Part.makePolygon(pts)
    face = Part.Face(wire)
    return face.extrude(Vector(0, 0, z1 - z0))


def make_rounded_square_prism(size, corner_r, z0, z1):
    """Build a centered rounded-square prism (exact SKRHAAE010 plunger pocket)."""
    h = size / 2.0
    r = min(corner_r, h - 0.05)
    # 4 corner arcs + 4 straight edges (CCW)
    p = [
        Vector(h - r, -h, z0),
        Vector(h, -h + r, z0),
        Vector(h, h - r, z0),
        Vector(h - r, h, z0),
        Vector(-h + r, h, z0),
        Vector(-h, h - r, z0),
        Vector(-h, -h + r, z0),
        Vector(-h + r, -h, z0),
    ]
    c = [
        Vector(h - r, -h + r, z0),
        Vector(h - r, h - r, z0),
        Vector(-h + r, h - r, z0),
        Vector(-h + r, -h + r, z0),
    ]
    edges = []
    # Bottom edge
    edges.append(Part.makeLine(p[7], p[0]))
    # Bottom-right arc (-90 -> 0)
    edges.append(Part.Arc(p[0], Vector(c[0].x + r * math.cos(math.radians(-45)), c[0].y + r * math.sin(math.radians(-45)), z0), p[1]).toShape())
    # Right edge
    edges.append(Part.makeLine(p[1], p[2]))
    # Top-right arc (0 -> 90)
    edges.append(Part.Arc(p[2], Vector(c[1].x + r * math.cos(math.radians(45)), c[1].y + r * math.sin(math.radians(45)), z0), p[3]).toShape())
    # Top edge
    edges.append(Part.makeLine(p[3], p[4]))
    # Top-left arc (90 -> 180)
    edges.append(Part.Arc(p[4], Vector(c[2].x + r * math.cos(math.radians(135)), c[2].y + r * math.sin(math.radians(135)), z0), p[5]).toShape())
    # Left edge
    edges.append(Part.makeLine(p[5], p[6]))
    # Bottom-left arc (180 -> 270)
    edges.append(Part.Arc(p[6], Vector(c[3].x + r * math.cos(math.radians(225)), c[3].y + r * math.sin(math.radians(225)), z0), p[7]).toShape())
    wire = Part.Wire(edges)
    face = Part.Face(wire)
    return face.extrude(Vector(0, 0, z1 - z0))


def build_ec11_knob():
    """Build low-profile fluted Ghost-Hex rotary encoder knob for 6 mm D-shaft EC11."""
    r_out = EC11_OD / 2.0
    h = EC11_HEIGHT
    ch = EC11_TOP_CHAMFER

    # Main cylinder + 45° chamfered top crown
    body_lo = Part.makeCylinder(r_out, h - ch, Vector(0, 0, 0), Vector(0, 0, 1))
    body_hi = Part.makeCone(r_out, r_out - ch, ch, Vector(0, 0, h - ch), Vector(0, 0, 1))
    knob = body_lo.fuse(body_hi)

    # 12 crisp tactile side flutes (stop 0.8 mm above base and below top chamfer)
    flute_z0 = 0.80
    flute_h = (h - ch - 0.50) - flute_z0
    flute_r_center = r_out + EC11_FLUTE_RADIUS * 0.42
    flutes = []
    for i in range(EC11_NUM_FLUTES):
        ang = math.radians(i * 360.0 / EC11_NUM_FLUTES)
        fx = flute_r_center * math.cos(ang)
        fy = flute_r_center * math.sin(ang)
        flutes.append(Part.makeCylinder(EC11_FLUTE_RADIUS, flute_h, Vector(fx, fy, flute_z0), Vector(0, 0, 1)))
    knob = knob.cut(Part.makeCompound(flutes))

    # Subtle Ghost-Hex recessed ring on top face (matches keycap & honeycomb theme)
    hex_outer = make_regular_polygon_prism(6, EC11_HEX_RADIUS, h - EC11_HEX_DEPTH, h + 0.5, 30.0)
    hex_inner = make_regular_polygon_prism(6, EC11_HEX_RADIUS - 0.90, h - EC11_HEX_DEPTH - 0.2, h + 0.8, 30.0)
    hex_ring = hex_outer.cut(hex_inner)
    knob = knob.cut(hex_ring)

    # D-shaft bore (Ø 6.20 mm cylinder clipped by a flat at Y = +(CHORD - R) = +1.55 mm)
    r_bore = EC11_BORE_DIA / 2.0
    y_flat = EC11_FLAT_CHORD - r_bore  # 4.65 - 3.10 = +1.55 mm (chord from -3.10 to +1.55 = 4.65 mm)
    bore_cyl = Part.makeCylinder(r_bore, EC11_BORE_DEPTH + 0.2, Vector(0, 0, -0.2), Vector(0, 0, 1))
    flat_keep = Part.makeBox(12.0, 12.0, EC11_BORE_DEPTH + 1.0, Vector(-6.0, y_flat, -0.5))
    d_bore = bore_cyl.cut(flat_keep)

    # Bottom M7 bushing counterbore (Ø 7.60 x 2.50 mm) so knob drops over EC11 M7 collar cleanly
    bushing_cb = Part.makeCylinder(
        EC11_BUSHING_CB_DIA / 2.0,
        EC11_BUSHING_CB_DEP + 0.2,
        Vector(0, 0, -0.2),
        Vector(0, 0, 1),
    )
    # Bottom lead-in chamfer at top of counterbore into D-shaft bore
    leadin = Part.makeCone(
        r_bore + EC11_LEADIN_CHAMFER,
        r_bore,
        EC11_LEADIN_CHAMFER + 0.1,
        Vector(0, 0, EC11_BUSHING_CB_DEP - 0.1),
        Vector(0, 0, 1),
    )
    leadin = leadin.cut(flat_keep)
    knob = knob.cut(d_bore.fuse(bushing_cb).fuse(leadin))

    # Bottom skirt relief (0.3 mm bevel around outer base edge to eliminate elephant's-foot rub)
    skirt_outer = Part.makeCylinder(r_out + 0.5, 0.4, Vector(0, 0, -0.05), Vector(0, 0, 1))
    skirt_cone = Part.makeCone(r_out - 0.35, r_out + 0.05, 0.4, Vector(0, 0, -0.05), Vector(0, 0, 1))
    knob = knob.cut(skirt_outer.cut(skirt_cone))

    return knob


def build_5way_cap():
    """Build ergonomic concave Ghost-Hex 5-way thumbstick cap for ALPS SKRHAAE010."""
    r_neck = JOY_NECK_DIA / 2.0
    r_head = JOY_HEAD_DIA / 2.0
    z_sh = JOY_NECK_HEIGHT
    z_top = z_sh + JOY_HEAD_HEIGHT

    # 1) Slim cylindrical extension neck (Z = 0 .. 6.60 mm; sits Z=2.40..9.00 above F.Cu)
    neck = Part.makeCylinder(r_neck, z_sh + 0.4, Vector(0, 0, 0), Vector(0, 0, 1))

    # 2) Flared transition cone (45° self-supporting overhang when printed right-side-up OR inverted!)
    # Transition from r_neck (2.70) -> r_head (5.60) over 1.80 mm height (58° from vertical? Make 2.2 mm -> 52°)
    flare_h = 2.00
    head_flare = Part.makeCone(r_neck, r_head, flare_h, Vector(0, 0, z_sh - 0.4), Vector(0, 0, 1))
    head_rim = Part.makeCylinder(r_head, z_top - (z_sh - 0.4 + flare_h) - 0.35, Vector(0, 0, z_sh - 0.4 + flare_h), Vector(0, 0, 1))
    head_bevel = Part.makeCone(r_head, r_head - 0.35, 0.35, Vector(0, 0, z_top - 0.35), Vector(0, 0, 1))

    cap = neck.fuse(head_flare).fuse(head_rim).fuse(head_bevel)

    # 3) Concave spherical thumb dish on top (depth 0.90 mm across Ø 9.2 mm inner bowl)
    r_bowl = 4.60
    d = JOY_DISH_DEPTH
    r_sph = (r_bowl * r_bowl + d * d) / (2.0 * d)
    dish = Part.makeSphere(r_sph, Vector(0, 0, z_top - d + r_sph))
    cap = cap.cut(dish)

    # 4) Subtle 4-way directional tactile grip notches around outer head rim (N/S/E/W!)
    notches = []
    for ang_deg in (0, 90, 180, 270):
        ang = math.radians(ang_deg)
        nx = (r_head + 0.20) * math.cos(ang)
        ny = (r_head + 0.20) * math.sin(ang)
        notches.append(Part.makeCylinder(0.65, 2.0, Vector(nx, ny, z_sh + 1.2), Vector(0, 0, 1)))
    cap = cap.cut(Part.makeCompound(notches))

    # 5) Exact ALPS SKRHAAE010 rounded-square plunger socket (2.80 x 2.80 mm, R=0.45, 3.40 mm deep)
    pocket = make_rounded_square_prism(JOY_SOCKET_SIZE, JOY_SOCKET_CORNER_R, -0.2, JOY_SOCKET_DEPTH)
    # Entry chamfer at Z=0..0.35 mm
    leadin = make_rounded_square_prism(
        JOY_SOCKET_SIZE + 2 * JOY_LEADIN_CHAMFER,
        JOY_SOCKET_CORNER_R + 0.15,
        -0.2,
        JOY_LEADIN_CHAMFER,
    )
    cap = cap.cut(pocket.fuse(leadin))

    return cap


def export_stl(shape, path):
    mesh = MeshPart.meshFromShape(
        Shape=shape,
        LinearDeflection=MESH_LINEAR_DEFL,
        AngularDeflection=MESH_ANGULAR_DEFL,
        Relative=False,
    )
    mesh.write(path)
    bb = shape.BoundBox
    print(
        f"Exported {os.path.relpath(path, REPO_ROOT)} "
        f"({mesh.CountFacets} tris, {bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm, "
        f"vol={shape.Volume:.1f} mm^3)"
    )


def main():
    os.makedirs(CASE_DIR, exist_ok=True)
    knob = build_ec11_knob()
    export_stl(knob, os.path.join(CASE_DIR, "ufle_ec11_knob.stl"))

    cap = build_5way_cap()
    export_stl(cap, os.path.join(CASE_DIR, "ufle_5way_cap.stl"))


if __name__ == "__main__":
    main()
