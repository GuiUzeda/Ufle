#!/usr/bin/env python3
"""
Parametric flat honeycomb bottom plate generator for the Ufle (FreeCAD B-Rep).

Uses the exact open-source PCB outline, 5 mounting holes, and reset switch position
from generate/generate_pcb.py — zero closed-source CAD dependencies.

Usage:
    freecadcmd generate/generate_plate.py

Outputs:
    case/ufle_honeycomb_plate_left.stl
    case/ufle_honeycomb_plate_right.stl
"""

import math
import os
import sys

# Allow running via `freecadcmd generate/generate_plate.py` or `python3` with FreeCAD on sys.path
for _fc_lib in ("/usr/lib/freecad/lib", "/usr/lib/freecad/lib64"):
    if os.path.isdir(_fc_lib) and _fc_lib not in sys.path:
        sys.path.append(_fc_lib)

import FreeCAD
from FreeCAD import Vector
import Part
import MeshPart

# =============================================================================
# USER PARAMETERS (all in mm) — Ufle custom PCB (B.Cu castellated SuperMini nRF52840)
# =============================================================================
PLATE_THICKNESS    = 1.6   # Flat base plate thickness
BOSS_TOTAL_HEIGHT  = 6.4   # Standoff top Z (1.6 plate + 4.8 cavity -> clears 4.16-4.46 mm B.Cu SuperMini + USB-C!)
BOSS_OUTER_DIA     = 5.4   # Lower insert barrel OD (Z = 0..4.4 mm, below all B.Cu sockets/diodes)
BOSS_TOP_COLLAR_DIA = 4.3  # Slim upper PCB landing collar OD (Z = 4.4..6.4 mm, R=2.15 clears D_ENC @ 2.29 & SW_3_4 @ 2.40)
BOSS_STEP_Z        = 4.4   # Transition Z from insert barrel to slim upper collar (0.20 mm below 1.8 mm Choc sockets)
BOSS_FLARE_DIA     = 6.6   # Base flare diameter where standoff meets plate (strictly below Z = 2.6 mm)
INSERT_HOLE_DIA    = 3.1   # M2 heat-set insert hole (installed from bottom Z=0..4.2 mm; pulls against internal step!)
SCREW_PILOT_DIA    = 2.3   # M2 screw clearance through upper slim collar (Z = 4.2..6.4 mm; leaves solid 1.0 mm collar wall)
INSERT_THROUGH     = True  # Bottom-entry M2x3/M2x4 heat-set insert barrel + upper M2 pilot bore
FLOOR_UNDER_INSERT = 0.8   # Unused when INSERT_THROUGH=True

# Honeycomb pattern
ENABLE_HONEYCOMB   = True  # False = solid bottom plate (e.g. use slicer infill instead)
HEX_RADIUS         = 3.8   # Hexagon circumradius (center to vertex)
HEX_WALL           = 1.5   # Minimum wall thickness between neighboring hexagons
BORDER_WIDTH       = 2.2   # Solid outer rim kept clear of hexagons
BOSS_KEEP_MARGIN   = 1.3   # Solid ring outside boss flare kept clear of hexagons

# Reset switch alignment
RESET_HOLE_DIA     = 0.0   # >0 cuts a dedicated round hole; 0.0 relies on ALIGN_HEX_TO_RESET
RESET_KEEP_MARGIN  = 2.0
ALIGN_HEX_TO_RESET = True  # Center a honeycomb hexagon dead-on the B.Cu reset switch

# Outer outline styling
OUTLINE_EXPANSION  = 0.0   # 0.0 = exact PCB outline (138.27 x 113.14 mm)
MESH_LINEAR_DEFL   = 0.05  # STL tessellation linear deflection (mm)
MESH_ANGULAR_DEFL  = 0.15  # STL tessellation angular deflection (rad)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT  = os.path.dirname(SCRIPT_DIR)
OUT_DIR    = os.path.join(REPO_ROOT, "case", "plates")
os.makedirs(OUT_DIR, exist_ok=True)

# =============================================================================
# EXACT OPEN-SOURCE LEFT-HALF PCB GEOMETRY (synchronized with generate_pcb.py)
# =============================================================================
LEFT_OUTLINE_DXF = [
    (-139.82, -75.07),
    (-138.82, -76.07),
    (-101.69, -76.07),
    (-101.69, -89.36),
    (-100.69, -90.36),
    (-83.64, -90.36),
    (-82.64, -89.36),
    (-82.64, -87.89),
    (-63.64, -87.89),
    (-63.64, -89.36),
    (-62.64, -90.36),
    (-44.76, -90.36),
    (-44.76, -91.32),
    (-44.02, -92.28),
    (-26.85, -96.91),
    (-11.41, -105.80),
    (-10.04, -105.43),
    (-1.55, -90.69),
    (-1.92, -89.33),
    (-6.14, -86.87),
    (-6.14, 0.00),
    (-25.52, 0.00),
    (-25.52, 1.55),
    (-26.52, 2.55),
    (-44.59, 2.64),
    (-44.59, 3.85),
    (-45.58, 4.85),
    (-63.64, 4.97),
    (-63.64, 6.33),
    (-64.64, 7.33),
    (-81.64, 7.34),
    (-82.64, 6.34),
    (-82.64, 4.84),
    (-100.69, 4.84),
    (-101.69, 3.84),
    (-101.69, 0.08),
    (-138.82, 0.08),
    (-139.82, -0.92),
]

LEFT_MOUNT_HOLES_DXF = [
    (-120.77, -18.95),  # Outer top
    (-120.77, -57.05),  # Outer bottom
    (-64.25, -68.86),   # Middle bottom
    (-43.88, -16.47),   # Inner top
    (-20.34, -81.00),   # Thumb cluster
]

LEFT_RESET_DXF = (-120.77, -38.00)  # B.Cu tactile reset switch (midway between outer pinky screws)

# Center all coordinates around (0, 0)
_CX = (min(p[0] for p in LEFT_OUTLINE_DXF) + max(p[0] for p in LEFT_OUTLINE_DXF)) / 2.0
_CY = (min(p[1] for p in LEFT_OUTLINE_DXF) + max(p[1] for p in LEFT_OUTLINE_DXF)) / 2.0

PCB_OUTLINE_LEFT = [(x - _CX, y - _CY) for x, y in LEFT_OUTLINE_DXF]
SCREWS_LEFT      = [(x - _CX, y - _CY) for x, y in LEFT_MOUNT_HOLES_DXF]
RESET_LEFT       = (LEFT_RESET_DXF[0] - _CX, LEFT_RESET_DXF[1] - _CY)


# =============================================================================
# 2D POLYGON & DISTANCE HELPERS
# =============================================================================
def ensure_ccw(pts):
    area = sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )
    return list(reversed(pts)) if area < 0 else list(pts)


def point_in_polygon(px, py, poly):
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def dist_point_to_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def min_dist_to_polygon_edges(px, py, poly):
    n = len(poly)
    return min(
        dist_point_to_segment(px, py, poly[i][0], poly[i][1], poly[(i + 1) % n][0], poly[(i + 1) % n][1])
        for i in range(n)
    )


def hexagon_vertices(cx, cy, radius):
    """Pointy-top hexagon vertices (CCW)."""
    return [
        (cx + radius * math.cos(math.radians(60 * k + 30)),
         cy + radius * math.sin(math.radians(60 * k + 30)))
        for k in range(6)
    ]


def generate_honeycomb_centers(outline, screws, reset_pos):
    if not ENABLE_HONEYCOMB:
        return []
    pitch = HEX_RADIUS * math.sqrt(3.0) + HEX_WALL
    dy = pitch * math.sqrt(3.0) / 2.0
    xs = [p[0] for p in outline]
    ys = [p[1] for p in outline]
    x_min, x_max = min(xs), max(xs)
    y_min, y_max = min(ys), max(ys)

    boss_clear = BOSS_FLARE_DIA / 2.0 + BOSS_KEEP_MARGIN
    reset_clear = (RESET_HOLE_DIA / 2.0 + RESET_KEEP_MARGIN) if RESET_HOLE_DIA > 0 else 0.0

    # Anchor symmetrically on reset_pos so left & right halves are exact mirror images
    ax, ay = reset_pos if ALIGN_HEX_TO_RESET else ((x_min + x_max) / 2.0, (y_min + y_max) / 2.0)

    r_min = int(math.floor((y_min - ay) / dy)) - 2
    r_max = int(math.ceil((y_max - ay) / dy)) + 2
    c_min = int(math.floor((x_min - ax) / pitch)) - 2
    c_max = int(math.ceil((x_max - ax) / pitch)) + 2

    centers = []
    for row in range(r_min, r_max + 1):
        y = ay + row * dy
        x_offset = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(c_min, c_max + 1):
            x = ax + col * pitch + x_offset
            if not point_in_polygon(x, y, outline):
                continue

            verts = hexagon_vertices(x, y, HEX_RADIUS)
            if any((not point_in_polygon(vx, vy, outline)) or (min_dist_to_polygon_edges(vx, vy, outline) < BORDER_WIDTH)
                   for vx, vy in verts):
                continue
            if any(math.hypot(x - sx, y - sy) < (HEX_RADIUS + boss_clear) for sx, sy in screws):
                continue
            if reset_clear > 0 and math.hypot(x - reset_pos[0], y - reset_pos[1]) < (HEX_RADIUS + reset_clear):
                continue
            centers.append((x, y))
    return centers


# =============================================================================
# FREECAD B-REP BUILDER
# =============================================================================
def wire_from_pts_2d(pts, z=0.0):
    vecs = [Vector(x, y, z) for x, y in pts]
    vecs.append(vecs[0])
    return Part.makePolygon(vecs)


def make_boss_solid(sx, sy):
    """Build one stepped M2 standoff boss: beefy Ø 5.4 mm lower insert barrel (Z=0..BOSS_STEP_Z)
    + base flare + slim Ø 4.3 mm upper PCB landing collar (Z=BOSS_STEP_Z..BOSS_TOTAL_HEIGHT)
    that clears B.Cu D_ENC (2.29 mm) and SW_3_4 (2.40 mm) with zero collision."""
    r_boss = BOSS_OUTER_DIA / 2.0
    r_collar = BOSS_TOP_COLLAR_DIA / 2.0
    r_flare = BOSS_FLARE_DIA / 2.0
    z_flare_top = min(BOSS_STEP_Z - 0.5, PLATE_THICKNESS + 1.0)
    z_taper_top = min(BOSS_TOTAL_HEIGHT - 1.8, BOSS_STEP_Z)

    p0 = Vector(sx, sy, 0.0)
    p1 = Vector(sx + r_flare, sy, 0.0)
    p2 = Vector(sx + r_flare, sy, PLATE_THICKNESS)
    p3 = Vector(sx + r_boss, sy, z_flare_top)
    p4 = Vector(sx + r_boss, sy, z_taper_top - 0.4)
    p5 = Vector(sx + r_collar, sy, z_taper_top)
    p6 = Vector(sx + r_collar, sy, BOSS_TOTAL_HEIGHT)
    p7 = Vector(sx, sy, BOSS_TOTAL_HEIGHT)
    wire = Part.makePolygon([p0, p1, p2, p3, p4, p5, p6, p7, p0])
    face = Part.Face(wire)
    return face.revolve(Vector(sx, sy, 0.0), Vector(0.0, 0.0, 1.0), 360.0)


def build_half(side, out_path):
    if side == "left":
        outline = ensure_ccw(PCB_OUTLINE_LEFT)
        screws = list(SCREWS_LEFT)
        reset_pos = RESET_LEFT
    else:
        outline = ensure_ccw([(-x, y) for x, y in PCB_OUTLINE_LEFT])
        screws = [(-x, y) for x, y in SCREWS_LEFT]
        reset_pos = (-RESET_LEFT[0], RESET_LEFT[1])

    outer_wire = wire_from_pts_2d(outline, z=0.0)
    if abs(OUTLINE_EXPANSION) > 1e-5:
        outer_wire = outer_wire.makeOffset2D(OUTLINE_EXPANSION, join=0)

    # 1. Build 2D base face with all honeycomb + optional reset cutouts in ONE fast OpenCASCADE extrusion
    hex_centers = generate_honeycomb_centers(outline, screws, reset_pos)
    inner_wires = []
    for hx, hy in hex_centers:
        # Clockwise inner wires for clean face orientation
        hpts = list(reversed(hexagon_vertices(hx, hy, HEX_RADIUS)))
        inner_wires.append(wire_from_pts_2d(hpts, z=0.0))

    if RESET_HOLE_DIA > 0:
        inner_wires.append(Part.Wire([Part.makeCircle(RESET_HOLE_DIA / 2.0, Vector(reset_pos[0], reset_pos[1], 0.0), Vector(0, 0, -1))]))

    plate_face = Part.Face([outer_wire] + inner_wires)
    solid = plate_face.extrude(Vector(0.0, 0.0, PLATE_THICKNESS))

    # 2. Fuse all 5 revolved M2 heat-set insert bosses
    bosses = [make_boss_solid(sx, sy) for sx, sy in screws]
    solid = solid.fuse(bosses)

    # 3. Cut bottom-entry M2 heat-set insert bore (Z=0..BOSS_STEP_Z-0.2) + upper M2 pilot bore (through Z=BOSS_TOTAL_HEIGHT)
    r_ins = INSERT_HOLE_DIA / 2.0
    r_pil = SCREW_PILOT_DIA / 2.0
    z_ins_top = BOSS_STEP_Z - 0.2
    holes = []
    for sx, sy in screws:
        holes.append(Part.makeCylinder(r_ins, z_ins_top + 0.5, Vector(sx, sy, -0.5), Vector(0, 0, 1)))
        holes.append(Part.makeCylinder(r_pil, BOSS_TOTAL_HEIGHT + 1.5, Vector(sx, sy, -0.5), Vector(0, 0, 1)))
    solid = solid.cut(Part.makeCompound(holes))
    solid = solid.removeSplitter()

    # 4. Tessellate cleanly & export STL
    mesh = MeshPart.meshFromShape(
        Shape=solid,
        LinearDeflection=MESH_LINEAR_DEFL,
        AngularDeflection=MESH_ANGULAR_DEFL,
        Relative=False,
    )
    mesh.write(out_path)
    bb = solid.BoundBox
    vol_cm3 = solid.Volume / 1000.0
    print(
        f"[{side:5s}] {out_path} | size=({bb.XLength:.2f} x {bb.YLength:.2f} x {bb.ZLength:.2f} mm) | "
        f"hexes={len(hex_centers)} | vol={vol_cm3:.2f} cm3 (~{vol_cm3 * 1.24:.1f}g PLA) | "
        f"valid={solid.isValid()} | mesh_solid={mesh.isSolid()}"
    )


def main():
    build_half("left", os.path.join(OUT_DIR, "ufle_honeycomb_plate_left.stl"))
    build_half("right", os.path.join(OUT_DIR, "ufle_honeycomb_plate_right.stl"))


if __name__ in ("__main__", os.path.splitext(os.path.basename(__file__))[0]):
    main()
