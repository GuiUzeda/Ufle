#!/usr/bin/env python3
"""
Parametric lightweight honeycomb top switch plate & nice!view cover generator for the Ufle (FreeCAD B-Rep).

100% open-source and self-contained — uses the exact PCB outline, 29 Choc V1 switch cutouts,
5 mounting holes, nice!view header, and EC11 / 5-way switch positions from generate/generate_pcb.py.
Zero closed-source vendor STL dependencies!

Generates FOUR top-plate sets plus a matching honeycomb nice!view retaining cover:
  1. nodisplay (no nice!view, no encoder/joystick):
     - case/ufle_top_plate_nodisplay_left.stl / _right.stl
     Slim 5.2 mm hollow honeycomb hood (4.0 mm internal cavity, 1.2 mm roof, 1.0 mm outer rim).

  2. niceview (dual nice!view, no encoder/joystick, BIG battery bay):
     - case/ufle_top_plate_niceview_left.stl / _right.stl
     Raised +2.0 mm for a continuous 17.0 x 53.1 x 6.2 mm (7.0 mm center) under-display battery bay,
     M2 insert holes, top cover locating sockets, and flush 10.4 mm edge-to-edge honeycomb lower wedge.

  3. nodisplay_controls (no nice!view + vertical EC11 left / 5-way directional switch right):
     - case/ufle_top_plate_nodisplay_controls_left.stl / _right.stl
     Edge-to-edge honeycomb controller hood + exact EC11 & 5-way directional cutouts.

  4. niceview_controls (dual nice!view + BIG battery bay + vertical EC11 left / 5-way switch right):
     - case/ufle_top_plate_niceview_controls_left.stl / _right.stl
     Big under-display battery bay + top cover sockets + controls wedge at exact 8.4 mm ergonomic height.

  5. nice!view retaining cover (print 2x, top-face-down, zero supports):
     - case/ufle_niceview_cover.stl
     1.2 mm honeycomb bezel with chamfered top locating pegs & exact M2 clearance holes.

Usage:
    python3 generate/generate_top_plate.py
    # or: freecadcmd generate/generate_top_plate.py
"""

import math
import os
import sys

for _fc_lib in ("/usr/lib/freecad/lib", "/usr/lib/freecad/lib64"):
    if os.path.isdir(_fc_lib) and _fc_lib not in sys.path:
        sys.path.append(_fc_lib)

import FreeCAD
from FreeCAD import Vector
import Part
import MeshPart

# =============================================================================
# USER PARAMETERS (all in mm)
# =============================================================================
PLATE_THICKNESS    = 2.20   # Standard Kailh Choc V1 switch plate height above PCB
SWITCH_CUTOUT      = 14.00  # Kailh Choc V1 switch cutout (14.0 x 14.0 mm)
PLATE_SCREW_DIA    = 2.30   # M2 screw clearance hole (clamps Ufle top plate + PCB cleanly!)

# Controller / honeycomb hood
CAVITY_HEIGHT      = 4.80   # Internal clearance underneath nodisplay hood (clears 4.50 mm right-angle JST-PH!)
ROOF_THICKNESS     = 1.20   # Honeycomb roof thickness (6 layers @ 0.2 mm)
COVER_WALL_MARGIN  = 1.00   # Thin non-structural outer perimeter wall around hood
HEX_RADIUS         = 2.95   # Hexagon circumradius on nodisplay cover roof
HEX_WALL           = 1.00   # Strut thickness between hexagons
NV_HEX_RADIUS      = 2.60   # Tighter hexagons for nice!view lower wedge
NV_HEX_WALL        = 1.00
MIN_CELL_AREA      = 3.0    # Drop tiny corner slivers (mm^2)
MIN_CELL_SPAN      = 1.1    # Drop clipped edge cells narrower than this (mm)

# Dual nice!view bay + expanded battery bay
NV_EXTRA_BATTERY_Z = 2.00   # Extra vertical clearance under nice!view (5.0 -> 7.0 mm)
NV_COVER_THICKNESS = 1.20   # Matching honeycomb nice!view retaining cover thickness
NV_RAIL_Z          = 5.00 + NV_EXTRA_BATTERY_Z           # 7.00 mm (bottom of nice!view PCB)
NV_POCKET_DEPTH    = 3.10   # Clears 2.90 mm real nice!view module (+0.20 mm LCD glass safety margin)
NV_DECK_Z          = NV_RAIL_Z + NV_POCKET_DEPTH         # 10.10 mm
NV_WEDGE_TOP_Z     = NV_DECK_Z + NV_COVER_THICKNESS      # 11.30 mm (flush with bolted-on cover)
NV_INSERT_HOLE_DIA = 3.10   # M2 heat-set insert hole for nice!view cover screws
NV_PEG_X_OFFSET    = 6.78   # Symmetric X offset of top locating pegs & bottom M2 holes
NV_M2_Y_DECK       = -8.21  # Deck Y coord of bottom M2 screw bosses
NV_PEG_Y_DECK      = 46.40  # Deck Y coord of top locating sockets
NV_DECK_Y_MIN      = -11.10 # Split line between upper nice!view deck and lower wedge

# Controls cutouts (left = vertical EC11, right = ALPS SKRHAAE010 5-way directional)
CONTROLS_WEDGE_Z   = 8.40   # Exact factory controls deck height (full 5-way cap tilt & knob clearance)
JOY5_RADIUS        = 4.70   # Ø 9.40 mm through-hole for 5-way stem & cap
JOY5_BEZEL         = 1.35   # Solid collar around 5-way hole before honeycomb starts

# Inner side wall & back/top (USB-C) wall uniform staggered clipped honeycomb grille
ENABLE_SIDE_WALL_HEX = True
ENABLE_BACK_WALL_HEX = True
SIDE_HEX_RADIUS      = 1.45   # Uniform circumradius for both nodisplay & niceview vertical grilles
SIDE_HEX_WALL        = 0.85   # Uniform strut thickness (2 perimeters @ 0.4 mm nozzle)
SIDE_MIN_CELL_AREA   = 1.8    # Drop tiny corner slivers (mm^2)
SIDE_MIN_CELL_SPAN   = 1.0    # Drop clipped edge cells narrower than this (mm)

# STL tessellation
MESH_LINEAR_DEFL   = 0.05
MESH_ANGULAR_DEFL  = 0.15

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT  = os.path.dirname(SCRIPT_DIR)
OUT_DIR    = os.path.join(REPO_ROOT, "case", "plates")
os.makedirs(OUT_DIR, exist_ok=True)

# =============================================================================
# EXACT OPEN-SOURCE LEFT-HALF PCB GEOMETRY (synchronized with generate_pcb.py)
# =============================================================================
LEFT_OUTLINE_DXF = [
    (-139.82, -75.07), (-138.82, -76.07), (-101.69, -76.07), (-101.69, -89.36),
    (-100.69, -90.36), (-83.64, -90.36),  (-82.64, -89.36),  (-82.64, -87.89),
    (-63.64, -87.89),  (-63.64, -89.36),  (-62.64, -90.36),  (-44.76, -90.36),
    (-44.76, -91.32),  (-44.02, -92.28),  (-26.85, -96.91),  (-11.41, -105.80),
    (-10.04, -105.43), (-1.55, -90.69),   (-1.92, -89.33),   (-6.14, -86.87),
    (-6.14, 0.00),     (-25.52, 0.00),    (-25.52, 1.55),    (-26.52, 2.55),
    (-44.59, 2.64),    (-44.59, 3.85),    (-45.58, 4.85),    (-63.64, 4.97),
    (-63.64, 6.33),    (-64.64, 7.33),    (-81.64, 7.34),    (-82.64, 6.34),
    (-82.64, 4.84),    (-100.69, 4.84),   (-101.69, 3.84),   (-101.69, 0.08),
    (-138.82, 0.08),   (-139.82, -0.92),
]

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

LEFT_MOUNT_HOLES_DXF = [
    (-120.77, -18.95), (-120.77, -57.05), (-64.25, -68.86),
    (-43.88, -16.47),  (-20.34, -81.00),
]

LEFT_ENC_DXF = (-15.85, -69.95)  # Matches both left EC11 and mirrored right 5-way switch

_CX = (min(p[0] for p in LEFT_OUTLINE_DXF) + max(p[0] for p in LEFT_OUTLINE_DXF)) / 2.0
_CY = (min(p[1] for p in LEFT_OUTLINE_DXF) + max(p[1] for p in LEFT_OUTLINE_DXF)) / 2.0

PCB_OUTLINE_LEFT = [(x - _CX, y - _CY) for x, y in LEFT_OUTLINE_DXF]
SWITCHES_LEFT    = [(x - _CX, y - _CY, rot) for _, _, x, y, rot in LEFT_SWITCHES_DXF]
SCREWS_LEFT      = [(x - _CX, y - _CY) for x, y in LEFT_MOUNT_HOLES_DXF]

# Left-half tower bounds (exact match to PCB controller bay: [-25.52, -6.14] x [0.00])
TOWER_X0_L = -25.52 - _CX   # +45.165
TOWER_X1_L = -6.14 - _CX    # +64.545 (width = 19.380 mm)
TOWER_XC_L = (TOWER_X0_L + TOWER_X1_L) / 2.0  # +54.855
TOWER_Y1   = 0.00 - _CY     # +49.230
CTRL_POS_L = (LEFT_ENC_DXF[0] - _CX, LEFT_ENC_DXF[1] - _CY)  # (+54.835, -20.720)

# Vertical EC11 cutout polygon relative to CTRL_POS_L (12.65 x 12.70 mm body + top 2-pin / bottom 3-pin tabs)
EC11_POLY_REL = [
    (-6.32, -6.41), (-6.32,  6.35), (-4.05,  6.35), (-3.93,  6.40),
    (-3.83,  6.48), (-3.76,  6.58), (-3.72,  6.69), (-3.70,  6.80), (-3.70,  7.57),
    ( 3.92,  7.57), ( 3.92,  6.80), ( 3.95,  6.62), ( 4.05,  6.46), ( 4.21,  6.35),
    ( 6.33,  6.35), ( 6.33, -6.41),
    ( 5.23, -6.41), ( 4.97, -6.45), ( 4.73, -6.55), ( 4.52, -6.71), ( 4.36, -6.91),
    ( 4.26, -7.15), ( 4.23, -7.41), ( 4.23, -7.58), (-4.38, -7.58), (-4.38, -7.18),
    (-4.41, -6.92), (-4.51, -6.68), (-4.67, -6.47), (-4.88, -6.41), (-5.38, -6.41),
]


# =============================================================================
# 2D GEOMETRY & HONEYCOMB HELPERS
# =============================================================================
def ensure_ccw(pts):
    area = sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )
    return list(reversed(pts)) if area < 0 else list(pts)


def poly_area(pts):
    if len(pts) < 3:
        return 0.0
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))) * 0.5


def clip_polygon_convex(subject, clip_poly):
    """Clip 2D polygon `subject` against CCW convex polygon `clip_poly`."""
    def inside(p, a, b):
        return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= -1e-9

    def intersect(p1, p2, a, b):
        dx1, dy1 = p2[0] - p1[0], p2[1] - p1[1]
        dx2, dy2 = b[0] - a[0], b[1] - a[1]
        denom = dx1 * dy2 - dy1 * dx2
        if abs(denom) < 1e-12:
            return p2
        t = ((a[0] - p1[0]) * dy2 - (a[1] - p1[1]) * dx2) / denom
        return (p1[0] + t * dx1, p1[1] + t * dy1)

    output = list(subject)
    n = len(clip_poly)
    for i in range(n):
        a = clip_poly[i]
        b = clip_poly[(i + 1) % n]
        if not output:
            return []
        inp = output
        output = []
        s = inp[-1]
        for e in inp:
            if inside(e, a, b):
                if not inside(s, a, b):
                    output.append(intersect(s, e, a, b))
                output.append(e)
            elif inside(s, a, b):
                output.append(intersect(s, e, a, b))
            s = e

    cleaned = []
    for p in output:
        if not cleaned or math.hypot(p[0] - cleaned[-1][0], p[1] - cleaned[-1][1]) > 1e-2:
            cleaned.append(p)
    if len(cleaned) > 1 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= 1e-2:
        cleaned.pop()
    return cleaned


def generate_clipped_hex_cells(clip_poly, radius, wall, y_anchor):
    clip_poly = ensure_ccw(clip_poly)
    xs = [p[0] for p in clip_poly]
    ys = [p[1] for p in clip_poly]
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)

    pitch = radius * math.sqrt(3.0) + wall
    dy = pitch * math.sqrt(3.0) / 2.0
    cx = (x0 + x1) / 2.0

    cells = []
    r_min = int(math.floor((y0 - radius - y_anchor) / dy)) - 1
    r_max = int(math.ceil((y1 + radius - y_anchor) / dy)) + 1
    c_span = int(math.ceil((x1 - x0) / pitch)) + 2

    for row in range(r_min, r_max + 1):
        y = y_anchor + row * dy
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-c_span, c_span + 1):
            x = cx + col * pitch + x_shift
            hex_pts = [
                (x + radius * math.cos(math.radians(60 * k + 30)),
                 y + radius * math.sin(math.radians(60 * k + 30)))
                for k in range(6)
            ]
            clipped = clip_polygon_convex(hex_pts, clip_poly)
            if len(clipped) < 3 or poly_area(clipped) < MIN_CELL_AREA:
                continue
            cxs = [p[0] for p in clipped]
            cys = [p[1] for p in clipped]
            if (max(cxs) - min(cxs)) >= MIN_CELL_SPAN and (max(cys) - min(cys)) >= MIN_CELL_SPAN:
                cells.append(clipped)
    return cells


def filter_cells_outside_circle(cells, cx, cy, min_r):
    kept = []
    for poly in cells:
        ok = True
        n = len(poly)
        for i in range(n):
            ax, ay = poly[i]
            bx, by = poly[(i + 1) % n]
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((cx - ax) * dx + (cy - ay) * dy) / l2))
            if math.hypot(ax + t * dx - cx, ay + t * dy - cy) < min_r:
                ok = False
                break
        if ok:
            kept.append(poly)
    return kept


def filter_cells_outside_box(cells, bx0, bx1, by0, by1):
    kept = []
    for poly in cells:
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        if max(xs) < bx0 or min(xs) > bx1 or max(ys) < by0 or min(ys) > by1:
            kept.append(poly)
    return kept


def sloped_front_y_left(x, margin=0.0):
    """Exact 30-deg sloped front edge of left-half tower (parallel to thumb switch (4,5)),
    offset inward perpendicularly by `margin` mm."""
    y_outer = -26.25 - (x - TOWER_X0_L) * 0.57735
    return y_outer + margin * 1.155


def sloped_front_y(x, side, margin=0.0):
    return sloped_front_y_left(x if side == "left" else -x, margin)


# =============================================================================
# FREECAD B-REP HELPERS
# =============================================================================
def wire_from_pts_2d(pts, z=0.0):
    vecs = [Vector(x, y, z) for x, y in pts]
    vecs.append(vecs[0])
    return Part.makePolygon(vecs)


def extrude_poly(pts, z0, z1):
    pts = ensure_ccw(pts)
    return Part.Face(wire_from_pts_2d(pts, z0)).extrude(Vector(0.0, 0.0, z1 - z0))


def make_box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def make_rounded_rect_wire(w, h, r, z, cx=0.0, cy=0.0):
    r = max(0.05, min(r, w / 2.0 - 1e-3, h / 2.0 - 1e-3))
    hw, hh = w / 2.0, h / 2.0
    ix, iy = hw - r, hh - r
    s45 = math.sqrt(0.5)
    p = [
        Vector(cx + hw, cy + iy, z), Vector(cx + ix, cy + hh, z),
        Vector(cx - ix, cy + hh, z), Vector(cx - hw, cy + iy, z),
        Vector(cx - hw, cy - iy, z), Vector(cx - ix, cy - hh, z),
        Vector(cx + ix, cy - hh, z), Vector(cx + hw, cy - iy, z),
    ]
    m = [
        Vector(cx + ix + r * s45, cy + iy + r * s45, z),
        Vector(cx - ix - r * s45, cy + iy + r * s45, z),
        Vector(cx - ix - r * s45, cy - iy - r * s45, z),
        Vector(cx + ix + r * s45, cy - iy - r * s45, z),
    ]
    return Part.Wire([
        Part.Arc(p[0], m[0], p[1]).toShape(), Part.makeLine(p[1], p[2]),
        Part.Arc(p[2], m[1], p[3]).toShape(), Part.makeLine(p[3], p[4]),
        Part.Arc(p[4], m[2], p[5]).toShape(), Part.makeLine(p[5], p[6]),
        Part.Arc(p[6], m[3], p[7]).toShape(), Part.makeLine(p[7], p[0]),
    ])


def rotated_rect_pts(cx, cy, w, h, deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    hw, hh = w / 2.0, h / 2.0
    return [
        (cx + dx * c - dy * s, cy + dx * s + dy * c)
        for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))
    ]


def build_base_switch_plate(side):
    """Build exact 2.2 mm Kailh Choc V1 switch plate with 29 switch cutouts & 5 M2 clearance holes."""
    if side == "left":
        outline = ensure_ccw(PCB_OUTLINE_LEFT)
        switches = list(SWITCHES_LEFT)
        screws = list(SCREWS_LEFT)
    else:
        outline = ensure_ccw([(-x, y) for x, y in PCB_OUTLINE_LEFT])
        switches = [(-x, y, -rot) for x, y, rot in SWITCHES_LEFT]
        screws = [(-x, y) for x, y in SCREWS_LEFT]

    outer_wire = wire_from_pts_2d(outline, 0.0)
    inner_wires = []
    for sx, sy, rot in switches:
        # CW inner wire for clean hole orientation
        pts = list(reversed(rotated_rect_pts(sx, sy, SWITCH_CUTOUT, SWITCH_CUTOUT, rot)))
        inner_wires.append(wire_from_pts_2d(pts, 0.0))
    for hx, hy in screws:
        inner_wires.append(Part.Wire([Part.makeCircle(PLATE_SCREW_DIA / 2.0, Vector(hx, hy, 0.0), Vector(0, 0, -1))]))

    return Part.Face([outer_wire] + inner_wires).extrude(Vector(0.0, 0.0, PLATE_THICKNESS))


def tower_bounds(side):
    if side == "left":
        return TOWER_X0_L, TOWER_X1_L, TOWER_XC_L
    return -TOWER_X1_L, -TOWER_X0_L, -TOWER_XC_L


def tower_poly(side, y_top=TOWER_Y1, margin=0.0):
    tx0, tx1, _ = tower_bounds(side)
    x0, x1 = tx0 + margin, tx1 - margin
    yt = y_top - margin
    return ensure_ccw([
        (x0, sloped_front_y(x0, side, margin)),
        (x1, sloped_front_y(x1, side, margin)),
        (x1, yt),
        (x0, yt),
    ])


def make_side_wall_hex_cuts(side, zones, radius=SIDE_HEX_RADIUS, wall=SIDE_HEX_WALL):
    """Build a uniform staggered clipped honeycomb grille in the YZ plane through ONLY the inner side wall.
    `zones` is a list of (y0, y1, z0, z1, z_anchor) rectangular bands inside the hollow cavity."""
    if not ENABLE_SIDE_WALL_HEX:
        return []
    tx0, tx1, _ = tower_bounds(side)
    if side == "left":
        x_start, x_len = tx1 - 1.80, 2.40
    else:
        x_start, x_len = tx0 - 0.60, 2.40

    pitch = radius * math.sqrt(3.0) + wall
    dz = pitch * math.sqrt(3.0) / 2.0

    cuts = []
    for y0, y1, z0, z1, z_anchor in zones:
        clip_rect = ensure_ccw([(y0, z0), (y1, z0), (y1, z1), (y0, z1)])
        y_ctr = (y0 + y1) / 2.0
        r_min = int(math.floor((z0 - radius - z_anchor) / dz)) - 1
        r_max = int(math.ceil((z1 + radius - z_anchor) / dz)) + 1
        c_span = int(math.ceil((y1 - y0) / pitch)) + 2

        for row in range(r_min, r_max + 1):
            cz = z_anchor + row * dz
            y_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
            for col in range(-c_span, c_span + 1):
                cy = y_ctr + col * pitch + y_shift
                hex_yz = [
                    (cy + radius * math.cos(math.radians(60 * k + 30)),
                     cz + radius * math.sin(math.radians(60 * k + 30)))
                    for k in range(6)
                ]
                clipped = clip_polygon_convex(hex_yz, clip_rect)
                if len(clipped) < 3 or poly_area(clipped) < SIDE_MIN_CELL_AREA:
                    continue
                ys = [p[0] for p in clipped]
                zs = [p[1] for p in clipped]
                if (max(ys) - min(ys)) < SIDE_MIN_CELL_SPAN or (max(zs) - min(zs)) < SIDE_MIN_CELL_SPAN:
                    continue
                vecs = [Vector(x_start, py, pz) for py, pz in clipped]
                vecs.append(vecs[0])
                face = Part.Face(Part.makePolygon(vecs))
                cuts.append(face.extrude(Vector(x_len, 0.0, 0.0)))
    return cuts


def make_back_wall_hex_cuts(side, z0, z1, z_anchor, radius=SIDE_HEX_RADIUS, wall=SIDE_HEX_WALL, x_margin=1.65):
    """Build a uniform staggered clipped honeycomb grille in the XZ plane through the back/top (USB-C) wall,
    aligned in Z with the inner side wall grille."""
    if not ENABLE_BACK_WALL_HEX:
        return []
    tx0, tx1, x_ctr = tower_bounds(side)
    x0, x1 = tx0 + x_margin, tx1 - x_margin
    y_start, y_len = TOWER_Y1 - 1.80, 2.40

    pitch = radius * math.sqrt(3.0) + wall
    dz = pitch * math.sqrt(3.0) / 2.0

    clip_rect = ensure_ccw([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
    r_min = int(math.floor((z0 - radius - z_anchor) / dz)) - 1
    r_max = int(math.ceil((z1 + radius - z_anchor) / dz)) + 1
    c_span = int(math.ceil((x1 - x0) / pitch)) + 2

    cuts = []
    for row in range(r_min, r_max + 1):
        cz = z_anchor + row * dz
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-c_span, c_span + 1):
            cx = x_ctr + col * pitch + x_shift
            hex_xz = [
                (cx + radius * math.cos(math.radians(60 * k + 30)),
                 cz + radius * math.sin(math.radians(60 * k + 30)))
                for k in range(6)
            ]
            clipped = clip_polygon_convex(hex_xz, clip_rect)
            if len(clipped) < 3 or poly_area(clipped) < SIDE_MIN_CELL_AREA:
                continue
            xs = [p[0] for p in clipped]
            zs = [p[1] for p in clipped]
            if (max(xs) - min(xs)) < SIDE_MIN_CELL_SPAN or (max(zs) - min(zs)) < SIDE_MIN_CELL_SPAN:
                continue
            vecs = [Vector(px, y_start, pz) for px, pz in clipped]
            vecs.append(vecs[0])
            face = Part.Face(Part.makePolygon(vecs))
            cuts.append(face.extrude(Vector(0.0, y_len, 0.0)))
    return cuts


def export_shape(shape, out_path, label, hex_count):
    shape = shape.removeSplitter()
    mesh = MeshPart.meshFromShape(
        Shape=shape,
        LinearDeflection=MESH_LINEAR_DEFL,
        AngularDeflection=MESH_ANGULAR_DEFL,
        Relative=False,
    )
    mesh.write(out_path)
    bb = shape.BoundBox
    vol_cm3 = shape.Volume / 1000.0
    print(
        f"[{label:21s}] {out_path} | size=({bb.XLength:.2f}x{bb.YLength:.2f}x{bb.ZLength:.2f}) | "
        f"hexes={hex_count:2d} | vol={vol_cm3:.2f} cm3 (~{vol_cm3 * 1.24:.1f}g PLA) | "
        f"valid={shape.isValid()} | solid={mesh.isSolid()}"
    )


# =============================================================================
# PLATE BUILDERS
# =============================================================================
def build_nodisplay_half(side, with_controls=False):
    plate = build_base_switch_plate(side)
    top_z = CAVITY_HEIGHT + ROOF_THICKNESS  # 5.2 mm

    # 1. Fuse slim 5.2 mm controller hood onto the 2.2 mm switch plate
    hood = extrude_poly(tower_poly(side, y_top=TOWER_Y1, margin=0.0), 0.0, top_z)
    solid = plate.fuse(hood)

    # 2. Hollow internal cavity up to CAVITY_HEIGHT (4.0 mm) leaving 1.0 mm outer walls
    cavity = extrude_poly(tower_poly(side, y_top=TOWER_Y1, margin=COVER_WALL_MARGIN), -0.5, CAVITY_HEIGHT)
    solid = solid.cut(cavity)

    # 3. Cut controls (optional) and edge-to-edge clipped honeycomb roof
    hex_clip = tower_poly(side, y_top=TOWER_Y1, margin=COVER_WALL_MARGIN + 0.08)
    cells = generate_clipped_hex_cells(hex_clip, HEX_RADIUS, HEX_WALL, y_anchor=TOWER_Y1 - COVER_WALL_MARGIN - 0.08)

    cuts = []
    if with_controls:
        if side == "left":
            ec11_pts = [(CTRL_POS_L[0] + dx, CTRL_POS_L[1] + dy) for dx, dy in EC11_POLY_REL]
            cuts.append(extrude_poly(ec11_pts, -0.5, top_z + 1.0))
            cells = filter_cells_outside_box(
                cells,
                CTRL_POS_L[0] - 7.7, CTRL_POS_L[0] + 7.7,
                CTRL_POS_L[1] - 9.0, CTRL_POS_L[1] + 9.0,
            )
        else:
            jx, jy = -CTRL_POS_L[0], CTRL_POS_L[1]
            cuts.append(Part.makeCylinder(JOY5_RADIUS, top_z + 1.5, Vector(jx, jy, -0.5), Vector(0, 0, 1)))
            cells = filter_cells_outside_circle(cells, jx, jy, JOY5_RADIUS + JOY5_BEZEL)

    for poly in cells:
        cuts.append(extrude_poly(poly, -0.5, top_z + 1.0))

    # 4. Uniform 2-row staggered clipped honeycomb grille on inner side wall & back/top wall (z = 0.75 .. 4.65)
    side_cuts = make_side_wall_hex_cuts(
        side, zones=[(-34.8, 47.2, 0.75, 4.65, 1.30)]
    )
    back_cuts = make_back_wall_hex_cuts(side, 0.75, 4.65, 1.30)
    cuts.extend(side_cuts)
    cuts.extend(back_cuts)

    if cuts:
        solid = solid.cut(Part.makeCompound(cuts))

    suffix = "nodisplay_controls" if with_controls else "nodisplay"
    out_path = os.path.join(OUT_DIR, f"ufle_top_plate_{suffix}_{side}.stl")
    export_shape(solid, out_path, f"{suffix}-{side}", len(cells) + len(side_cuts) + len(back_cuts))


def build_niceview_half(side, with_controls=False):
    plate = build_base_switch_plate(side)
    tx0, tx1, x_ctr = tower_bounds(side)
    wedge_z = CONTROLS_WEDGE_Z if with_controls else NV_WEDGE_TOP_Z

    # 1. Fuse upper nice!view deck (z=9.2 mm) + lower wedge (z=10.4 mm flush, or 8.4 mm for controls)
    upper_deck = make_box(tx0, tx1, NV_DECK_Y_MIN, TOWER_Y1, 0.0, NV_DECK_Z)
    lower_wedge = extrude_poly(tower_poly(side, y_top=NV_DECK_Y_MIN, margin=0.0), 0.0, wedge_z)
    solid = plate.fuse([upper_deck, lower_wedge])

    cuts = []

    # 2. Exact nice!view display pocket (14.40 x 39.29 x 3.10 mm, resting on z = NV_RAIL_Z = 7.0 mm)
    #    +0.20 mm/side FDM clearance around 14.0 mm PCB & +0.20 mm Z clearance above 2.90 mm module
    cuts.append(make_box(x_ctr - 7.20, x_ctr + 7.20, 3.37, 42.66, NV_RAIL_Z, NV_DECK_Z + 1.0))

    # 3. Open 5-pin header pass-through (13.50 mm wide at Y = 3.37..8.20 so 12.70 mm header clears rails!)
    #    + center battery clearance (12.24 mm wide along Y = 8.20..42.60 preserving full PCB support rails)
    cuts.append(make_box(x_ctr - 6.75, x_ctr + 6.75, 3.37,  8.20, -0.5, NV_RAIL_Z + 0.05))
    cuts.append(make_box(x_ctr - 6.12, x_ctr + 6.12, 8.20, 42.60, -0.5, NV_RAIL_Z + 0.05))

    # 4. Continuous full-width expanded battery + wire bay (17.0 x 53.1 x 6.2 mm) directly under nice!view!
    cuts.append(make_box(tx0 + 1.20, tx1 - 1.20, -5.20, 47.90, -0.5, NV_RAIL_Z - 0.80))

    # 5. Two M2 heat-set insert bosses on the deck for ufle_niceview_cover.stl
    for sx in (-1.0, 1.0):
        mx = x_ctr + sx * NV_PEG_X_OFFSET
        cuts.append(Part.makeCylinder(
            NV_INSERT_HOLE_DIA / 2.0, NV_DECK_Z - 4.0 + 0.5,
            Vector(mx, NV_M2_Y_DECK, 4.0), Vector(0, 0, 1),
        ))

    # 6. Two top locating sockets (1.9 x 1.9 x 1.2 mm) to lock the top end of ufle_niceview_cover.stl
    for sx in (-1.0, 1.0):
        px = x_ctr + sx * NV_PEG_X_OFFSET
        cuts.append(make_box(px - 0.95, px + 0.95, NV_PEG_Y_DECK - 0.95, NV_PEG_Y_DECK + 0.95,
                             NV_DECK_Z - 1.20, NV_DECK_Z + 0.5))

    # 7. Hollow the lower wedge cleanly underneath (leaving 1.0 mm perimeter wall + roof)
    wedge_cav_z = (CONTROLS_WEDGE_Z - 1.40) if with_controls else (NV_WEDGE_TOP_Z - ROOF_THICKNESS)
    cuts.append(extrude_poly(tower_poly(side, y_top=NV_DECK_Y_MIN, margin=COVER_WALL_MARGIN), -0.5, wedge_cav_z))

    # 8. Lower wedge cutouts: edge-to-edge honeycomb, or EC11 (left) / 5-way directional (right) + hex vents
    hex_clip = tower_poly(side, y_top=NV_DECK_Y_MIN, margin=COVER_WALL_MARGIN + 0.08)
    hr = 2.10 if with_controls else NV_HEX_RADIUS
    hw = 0.95 if with_controls else NV_HEX_WALL
    cells = generate_clipped_hex_cells(hex_clip, hr, hw, y_anchor=NV_DECK_Y_MIN - COVER_WALL_MARGIN - 0.08)

    if with_controls:
        if side == "left":
            ec11_pts = [(CTRL_POS_L[0] + dx, CTRL_POS_L[1] + dy) for dx, dy in EC11_POLY_REL]
            cuts.append(extrude_poly(ec11_pts, -0.5, wedge_z + 1.0))
            cells = filter_cells_outside_box(
                cells,
                CTRL_POS_L[0] - 7.7, CTRL_POS_L[0] + 7.7,
                CTRL_POS_L[1] - 9.0, CTRL_POS_L[1] + 9.0,
            )
        else:
            jx, jy = -CTRL_POS_L[0], CTRL_POS_L[1]
            cuts.append(Part.makeCylinder(JOY5_RADIUS, wedge_z + 1.5, Vector(jx, jy, -0.5), Vector(0, 0, 1)))
            cells = filter_cells_outside_circle(cells, jx, jy, JOY5_RADIUS + JOY5_BEZEL)

    for poly in cells:
        cuts.append(extrude_poly(poly, -0.5, wedge_z + 1.0))

    # 9. Uniform staggered clipped honeycomb grille on inner side wall & back/top wall (matches nodisplay scale!)
    #    Upper battery bay + back/top wall: z = 0.80 .. 5.85 (2 staggered rows cleanly below 6.2 mm rail overhang)
    #    Lower wedge: z = 0.80 .. 9.85 on niceview (3 staggered rows) or 0.80 .. 6.60 on controls (2 rows)
    lower_z_max = 6.60 if with_controls else 9.85
    side_cuts = make_side_wall_hex_cuts(
        side,
        zones=[
            (-34.6, -13.1, 0.80, lower_z_max, 2.30),
            (-4.2,   46.8, 0.80, 5.85,        2.30),
        ],
    )
    back_cuts = make_back_wall_hex_cuts(side, 0.80, 5.85, 2.30)
    cuts.extend(side_cuts)
    cuts.extend(back_cuts)

    solid = solid.cut(Part.makeCompound(cuts))

    suffix = "niceview_controls" if with_controls else "niceview"
    out_path = os.path.join(OUT_DIR, f"ufle_top_plate_{suffix}_{side}.stl")
    export_shape(solid, out_path, f"{suffix}-{side}", len(cells) + len(side_cuts) + len(back_cuts))


def build_niceview_cover():
    """Symmetric featherweight honeycomb nice!view retaining cover (print 2x, top-face-down, zero supports).
    Exact 0.000 mm alignment with niceview & niceview_controls decks!"""
    w = TOWER_X1_L - TOWER_X0_L         # 19.38 mm
    h = TOWER_Y1 - NV_DECK_Y_MIN        # 60.33 mm
    y_deck_ctr = (NV_DECK_Y_MIN + TOWER_Y1) / 2.0  # +19.065
    t = NV_COVER_THICKNESS              # 1.20 mm

    cover = Part.Face(make_rounded_rect_wire(w, h, 0.4, 0.0)).extrude(Vector(0.0, 0.0, t))

    # 1. Fuse two chamfered underside locating pegs sticking UP from z=t (printed top-face-down!)
    #    1.66 x 1.66 mm base inside 1.90 x 1.90 mm deck sockets (+0.12 mm/side crisp FDM fit, zero Col-5 play)
    peg_y = NV_PEG_Y_DECK - y_deck_ctr  # +27.335
    pegs = []
    for sx in (-1.0, 1.0):
        px = sx * NV_PEG_X_OFFSET
        s0, s1 = 0.83, 0.60
        w0 = wire_from_pts_2d([(px - s0, peg_y - s0), (px + s0, peg_y - s0), (px + s0, peg_y + s0), (px - s0, peg_y + s0)], t - 0.1)
        w1 = wire_from_pts_2d([(px - s0, peg_y - s0), (px + s0, peg_y - s0), (px + s0, peg_y + s0), (px - s0, peg_y + s0)], t + 0.7)
        w2 = wire_from_pts_2d([(px - s1, peg_y - s1), (px + s1, peg_y - s1), (px + s1, peg_y + s1), (px - s1, peg_y + s1)], t + 1.0)
        pegs.append(Part.makeLoft([w0, w1, w2], True, True))
    cover = cover.fuse(pegs)

    # 2. Cut display window (12.00 x 27.20 mm), M2 screw holes, and matching top/bottom honeycomb vents
    win_cy = 23.53 - y_deck_ctr  # +4.465
    m2_y = NV_M2_Y_DECK - y_deck_ctr  # -27.275
    cuts = [make_box(-6.00, 6.00, win_cy - 13.60, win_cy + 13.60, -0.5, t + 0.5)]
    for sx in (-1.0, 1.0):
        cuts.append(Part.makeCylinder(1.15, t + 1.0, Vector(sx * NV_PEG_X_OFFSET, m2_y, -0.5), Vector(0, 0, 1)))

    hx = w / 2.0 - 1.00
    bot_zone = [(-hx, m2_y + 3.2), (hx, m2_y + 3.2), (hx, win_cy - 15.0), (-hx, win_cy - 15.0)]
    bot_cells = generate_clipped_hex_cells(bot_zone, radius=2.45, wall=0.95, y_anchor=win_cy - 17.5)

    top_r, top_w = 2.45, 0.95
    top_pitch = top_r * math.sqrt(3.0) + top_w
    top_dy = top_pitch * math.sqrt(3.0) / 2.0
    top_y0 = win_cy + 15.0
    top_zone_main = [(-hx, top_y0), (hx, top_y0), (hx, peg_y - 2.15), (-hx, peg_y - 2.15)]
    top_zone_mid  = [(-4.4, top_y0), (4.4, top_y0), (4.4, h / 2.0 - 1.05), (-4.4, h / 2.0 - 1.05)]
    top_cells = []
    for col in range(-2, 3):
        x = col * top_pitch
        pts = [(x + top_r * math.cos(math.radians(60 * k + 30)),
                top_y0 + 2.85 + top_r * math.sin(math.radians(60 * k + 30))) for k in range(6)]
        c = clip_polygon_convex(pts, top_zone_main)
        if len(c) >= 3 and poly_area(c) >= MIN_CELL_AREA:
            cxs = [p[0] for p in c]; cys = [p[1] for p in c]
            if (max(cxs) - min(cxs)) >= MIN_CELL_SPAN and (max(cys) - min(cys)) >= MIN_CELL_SPAN:
                top_cells.append(c)
    for col in (-1, 0):
        x = (col + 0.5) * top_pitch
        pts = [(x + top_r * math.cos(math.radians(60 * k + 30)),
                top_y0 + 2.85 + top_dy + top_r * math.sin(math.radians(60 * k + 30))) for k in range(6)]
        c = clip_polygon_convex(pts, top_zone_mid)
        if len(c) >= 3 and poly_area(c) >= MIN_CELL_AREA:
            cxs = [p[0] for p in c]; cys = [p[1] for p in c]
            if (max(cxs) - min(cxs)) >= MIN_CELL_SPAN and (max(cys) - min(cys)) >= MIN_CELL_SPAN:
                top_cells.append(c)

    all_cells = bot_cells + top_cells
    for poly in all_cells:
        cuts.append(extrude_poly(poly, -0.5, t + 0.5))

    cover = cover.cut(Part.makeCompound(cuts))
    export_shape(cover, os.path.join(OUT_DIR, "ufle_niceview_cover.stl"), "niceview-cover", len(all_cells))


def main():
    for side in ("left", "right"):
        build_nodisplay_half(side, with_controls=False)
    for side in ("left", "right"):
        build_niceview_half(side, with_controls=False)
    for side in ("left", "right"):
        build_nodisplay_half(side, with_controls=True)
    for side in ("left", "right"):
        build_niceview_half(side, with_controls=True)
    build_niceview_cover()


if __name__ in ("__main__", os.path.splitext(os.path.basename(__file__))[0]):
    main()
