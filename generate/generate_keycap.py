#!/usr/bin/env python3
"""
Parametric flat, skirtless, chamfered "Ghost Honeycomb" Choc V1 keycap generator for the Ufle (FreeCAD B-Rep).

Design highlights:
  - Flat 18.0 x 18.0 mm typing surface (prints top-face-down on PEI, zero supports).
  - Sleek 1.8 mm skirtless floating tile with a 0.75 mm 45-deg top chamfer so per-key backlight
    shines freely 360-deg underneath and edges glide smoothly under fingertips.
  - Deep "Ghost Honeycomb" pockets carved into the underside, leaving a smooth sealed top skin
    (0.40 mm standard / 0.25 mm extra-bright) for glowing honeycomb backlight diffusion.
  - Exact Kailh Choc V1 dual-prong stem (1.186 x 2.988 x 3.10 mm, 5.70 mm pitch, tapered lead-in
    tips, and 0.65 mm base fillets on a solid central stem bridge).

Usage:
    python3 generate/generate_keycap.py
    # or: freecadcmd generate/generate_keycap.py

Outputs:
    case/ufle_keycap_ghost_hex.stl         (0.40 mm diffuser skin - standard alpha/mod)
    case/ufle_keycap_ghost_hex_bright.stl  (0.25 mm diffuser skin - darker/more opaque filaments)
    case/ufle_keycap_ghost_hex_homing.stl  (0.40 mm skin + subtle recessed hex ring on top for F/J/thumbs)
    case/ufle_keycap_sampler.stl           (3-cap test strip: standard + bright + homing, ~5 min print)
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
import Mesh
import MeshPart

# =============================================================================
# USER PARAMETERS (all in mm)
# =============================================================================
CAP_W              = 17.80   # Keycap width (19.05 mm pitch; +0.10 mm/side extra Col-5 tower clearance)
CAP_H              = 17.80   # Keycap length
CAP_CORNER_R       = 1.60    # Outer corner radius
TILE_THICKNESS     = 1.80    # Total floating tile thickness (no hanging skirt)
TOP_CHAMFER        = 0.75    # 45-deg finger chamfer at typing face (z = 0..0.75)
BOT_CHAMFER        = 0.20    # Subtle underside edge bevel (z = 1.60..1.80)

# Ghost Honeycomb parameters
SKIN_STANDARD      = 0.40    # Exact 3 layers (0.20 + 2*0.10 mm) — white / light / translucent filament
SKIN_BRIGHT        = 0.30    # Exact 2 layers (0.20 + 1*0.10 mm) — darker/more opaque filament
RIM_MARGIN         = 1.15    # Solid outer rim width around the honeycomb pockets
HEX_RADIUS         = 1.95    # Circumradius of underside diffuser hexagons
HEX_WALL           = 0.85    # Strut thickness between hexagons
MIN_CELL_AREA      = 2.2     # Drop tiny corner slivers (mm^2)
MIN_CELL_SPAN      = 1.0     # Drop cells narrower than this (mm)

# Choc V1 stem parameters
# Flat 0.60 mm standoff pad seats flush on top of the Choc V1 stem (zero slot wedging & full 3.0 mm travel clearance!)
STEM_STANDOFF_H    = 0.60    # Flat central standoff pad above tile underside (z = 1.80..2.40 mm)
PRONG_PITCH        = 5.70    # Center-to-center spacing (x = +-2.85 mm)
PRONG_T            = 1.186   # Prong thickness in X (tweak +-0.02 if fit is loose/tight)
PRONG_W            = 2.988   # Prong width in Y
PRONG_LEN          = 3.20    # Prong length below standoff pad (z = 2.40..5.60 mm; fits 3.4 mm Choc slot)
PRONG_CORNER_R     = 0.32    # Prong corner rounding
STEM_ISLAND_W      = 8.40    # Solid central bridge + flat standoff pad (fits inside 10.0 x 5.7 mm stem top)
STEM_ISLAND_H      = 4.40
STEM_ISLAND_R      = 1.10

# Tactile homing Option 1: recessed hexagon ring on smooth top face (for F / J / thumb keys)
# Sized strictly inside STEM_ISLAND with >=0.5 mm pocket margin & exact 0.20 mm Layer-1 depth
HOMING_HEX_OUTER_R = 2.25    # Outer circumradius of recessed hex ring on typing face
HOMING_HEX_WIDTH   = 0.55    # Exact perpendicular flat-to-flat groove width
HOMING_HEX_DEPTH   = 0.20    # Exact 1-layer tactile recess depth at first_layer_height=0.20 mm

# Tactile homing Option 2: perforated micro-bevel honeycomb with solid hex prong nodes & center hex dimple
PERF_RIM_MARGIN    = 0.90    # Razor-thin continuous 45-deg bevel crown (zero edge notches)
PERF_HEX_RADIUS    = 1.65    # Fine through-cut honeycomb circumradius
PERF_HEX_WALL      = 0.85    # Strut thickness between through-hexes (2 welded perimeters @ 0.4 mm)
PERF_MIN_CELL_AREA = 1.8     # Drop tiny corner slivers (mm^2)
PERF_MIN_CELL_SPAN = 0.95    # Drop edge cells narrower than this (mm)

MESH_LINEAR_DEFL   = 0.03    # Fine STL tessellation for smooth chamfers & Choc prongs
MESH_ANGULAR_DEFL  = 0.12

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT  = os.path.dirname(SCRIPT_DIR)
OUT_DIR    = os.path.join(REPO_ROOT, "case", "keycaps")
os.makedirs(OUT_DIR, exist_ok=True)


# =============================================================================
# 2D POLYGON HELPERS
# =============================================================================
def rounded_rect_pts(w, h, r, segs=8):
    """CCW rounded rectangle centered at (0, 0)."""
    r = min(r, w / 2.0 - 1e-4, h / 2.0 - 1e-4)
    hw, hh = w / 2.0, h / 2.0
    corners = [
        (hw - r, hh - r, 0.0, math.pi / 2.0),
        (-hw + r, hh - r, math.pi / 2.0, math.pi),
        (-hw + r, -hh + r, math.pi, 1.5 * math.pi),
        (hw - r, -hh + r, 1.5 * math.pi, 2.0 * math.pi),
    ]
    pts = []
    for cx, cy, a0, a1 in corners:
        for i in range(segs + 1):
            a = a0 + (a1 - a0) * i / segs
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if not pts or math.hypot(p[0] - pts[-1][0], p[1] - pts[-1][1]) > 1e-4:
                pts.append(p)
    if len(pts) > 1 and math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1]) <= 1e-4:
        pts.pop()
    return pts


def ensure_ccw(pts):
    area = sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )
    return list(reversed(pts)) if area < 0 else list(pts)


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


def poly_area(pts):
    if len(pts) < 3:
        return 0.0
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                   for i in range(len(pts)))) * 0.5


def wire_from_pts_2d(pts, z=0.0):
    vecs = [Vector(x, y, z) for x, y in pts]
    vecs.append(vecs[0])
    return Part.makePolygon(vecs)


# =============================================================================
# FREECAD B-REP BUILDERS
# =============================================================================
def make_rounded_rect_wire(w, h, r, z, cx=0.0, cy=0.0):
    """Exact arc+line rounded rectangle Wire (CCW) at height z — ideal for ruled B-Rep lofts."""
    r = max(0.05, min(r, w / 2.0 - 1e-3, h / 2.0 - 1e-3))
    hw, hh = w / 2.0, h / 2.0
    ix, iy = hw - r, hh - r

    p_tr0 = Vector(cx + hw, cy + iy, z)
    p_tr1 = Vector(cx + ix, cy + hh, z)
    p_tl0 = Vector(cx - ix, cy + hh, z)
    p_tl1 = Vector(cx - hw, cy + iy, z)
    p_bl0 = Vector(cx - hw, cy - iy, z)
    p_bl1 = Vector(cx - ix, cy - hh, z)
    p_br0 = Vector(cx + ix, cy - hh, z)
    p_br1 = Vector(cx + hw, cy - iy, z)

    s45 = math.sqrt(0.5)
    m_tr = Vector(cx + ix + r * s45, cy + iy + r * s45, z)
    m_tl = Vector(cx - ix - r * s45, cy + iy + r * s45, z)
    m_bl = Vector(cx - ix - r * s45, cy - iy - r * s45, z)
    m_br = Vector(cx + ix + r * s45, cy - iy - r * s45, z)

    edges = [
        Part.Arc(p_tr0, m_tr, p_tr1).toShape(),
        Part.makeLine(p_tr1, p_tl0),
        Part.Arc(p_tl0, m_tl, p_tl1).toShape(),
        Part.makeLine(p_tl1, p_bl0),
        Part.Arc(p_bl0, m_bl, p_bl1).toShape(),
        Part.makeLine(p_bl1, p_br0),
        Part.Arc(p_br0, m_br, p_br1).toShape(),
        Part.makeLine(p_br1, p_tr0),
    ]
    return Part.Wire(edges)


def make_floating_tile_body(top_chamfer=TOP_CHAMFER):
    """Build skirtless 17.8 x 17.8 x 1.8 mm flat chamfered tile (top face at z=0, underside at z=1.8)."""
    w_top  = make_rounded_rect_wire(CAP_W - 2 * top_chamfer, CAP_H - 2 * top_chamfer,
                                    max(0.4, CAP_CORNER_R - top_chamfer), 0.0)
    w_mid0 = make_rounded_rect_wire(CAP_W, CAP_H, CAP_CORNER_R, top_chamfer)
    w_mid1 = make_rounded_rect_wire(CAP_W, CAP_H, CAP_CORNER_R, TILE_THICKNESS - BOT_CHAMFER)
    w_bot  = make_rounded_rect_wire(CAP_W - 2 * BOT_CHAMFER, CAP_H - 2 * BOT_CHAMFER,
                                    max(0.4, CAP_CORNER_R - BOT_CHAMFER), TILE_THICKNESS)
    return Part.makeLoft([w_top, w_mid0, w_mid1, w_bot], True, True)


def make_choc_prong(cx):
    """Build one Choc V1 prong sticking UP from the flat standoff pad (z = TILE_THICKNESS + STEM_STANDOFF_H)
    with a tiny 0.08 mm root relief (fits inside Choc slot mouth chamfer without wedging!) and tapered tip."""
    z_base = TILE_THICKNESS + STEM_STANDOFF_H
    profile = [
        (-0.30,  0.08),  # embed cleanly into flat standoff pad
        ( 0.00,  0.08),  # tiny root relief fits inside 0.10 mm Choc slot mouth chamfer
        ( 0.08,  0.00),  # full straight bearing shaft begins immediately
        (PRONG_LEN - 0.40,  0.00),
        (PRONG_LEN - 0.18, -0.06),
        (PRONG_LEN,        -0.18),
    ]
    wires = []
    for dz, ex in profile:
        tw = max(0.4, PRONG_T + 2.0 * ex)
        th = max(0.8, PRONG_W + 2.0 * ex)
        cr = max(0.15, min(PRONG_CORNER_R + ex * 0.5, tw / 2.0 - 0.05))
        wires.append(make_rounded_rect_wire(tw, th, cr, z_base + dz, cx=cx, cy=0.0))
    return Part.makeLoft(wires, True, True)


def make_homing_hex_ring():
    """Recessed pointy-top hexagonal ring at z = 0 (typing face) for tactile homing on F/J/thumbs."""
    r_out = HOMING_HEX_OUTER_R
    # Divide by cos(30 deg) so flat-to-flat perpendicular groove width equals HOMING_HEX_WIDTH exactly
    r_in = HOMING_HEX_OUTER_R - (HOMING_HEX_WIDTH / math.cos(math.radians(30.0)))
    out_pts = [(r_out * math.cos(math.radians(60 * k + 30)), r_out * math.sin(math.radians(60 * k + 30))) for k in range(6)]
    in_pts  = [(r_in  * math.cos(math.radians(60 * k + 30)), r_in  * math.sin(math.radians(60 * k + 30))) for k in range(6)]
    face = Part.Face([wire_from_pts_2d(out_pts, -0.10), wire_from_pts_2d(list(reversed(in_pts)), -0.10)])
    return face.extrude(Vector(0.0, 0.0, HOMING_HEX_DEPTH + 0.10))


def generate_ghost_hex_cells():
    """Symmetric edge-to-edge honeycomb cells clipped to the inner rounded boundary of the tile."""
    clip_poly = rounded_rect_pts(
        CAP_W - 2 * RIM_MARGIN,
        CAP_H - 2 * RIM_MARGIN,
        max(0.4, CAP_CORNER_R - RIM_MARGIN * 0.5),
        segs=6,
    )
    pitch = HEX_RADIUS * math.sqrt(3.0) + HEX_WALL
    dy = pitch * math.sqrt(3.0) / 2.0

    cells = []
    for row in range(-4, 5):
        y = row * dy
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-4, 5):
            x = col * pitch + x_shift
            if abs(x) < STEM_ISLAND_W / 2.0 - 0.5 and abs(y) < STEM_ISLAND_H / 2.0 - 0.5:
                continue
            hex_pts = [
                (x + HEX_RADIUS * math.cos(math.radians(60 * k + 30)),
                 y + HEX_RADIUS * math.sin(math.radians(60 * k + 30)))
                for k in range(6)
            ]
            clipped = clip_polygon_convex(hex_pts, clip_poly)
            if len(clipped) < 3 or poly_area(clipped) < MIN_CELL_AREA:
                continue
            xs = [p[0] for p in clipped]
            ys = [p[1] for p in clipped]
            if (max(xs) - min(xs)) < MIN_CELL_SPAN or (max(ys) - min(ys)) < MIN_CELL_SPAN:
                continue
            cells.append(clipped)
    return cells


def build_ghost_hex_keycap(skin_thickness, homing=False):
    """Build one complete skirtless chamfered Ghost Honeycomb Choc V1 keycap (top-face-down)."""
    cap = make_floating_tile_body()

    # 1. Cut deep Ghost Honeycomb diffuser pockets into the underside
    cells = generate_ghost_hex_cells()
    pocket_h = (TILE_THICKNESS + 0.5) - skin_thickness
    hex_solids = [
        Part.Face(wire_from_pts_2d(pts, skin_thickness)).extrude(Vector(0.0, 0.0, pocket_h))
        for pts in cells
    ]
    cap = cap.cut(Part.makeCompound(hex_solids))

    # 2. Fuse solid central stem bridge + 0.60 mm flat standoff pad + both zero-wedge Choc V1 prongs
    z_isl0 = max(0.15, skin_thickness - 0.1)
    island_wire = make_rounded_rect_wire(STEM_ISLAND_W, STEM_ISLAND_H, STEM_ISLAND_R, z_isl0)
    island = Part.Face(island_wire).extrude(Vector(0.0, 0.0, (TILE_THICKNESS + STEM_STANDOFF_H) - z_isl0))
    prong_l = make_choc_prong(-PRONG_PITCH / 2.0)
    prong_r = make_choc_prong(+PRONG_PITCH / 2.0)
    cap = cap.fuse([island, prong_l, prong_r])

    # 3. Optional tactile recessed hex ring on typing face (z = 0)
    if homing:
        cap = cap.cut(make_homing_hex_ring())

    cap = cap.removeSplitter()
    mesh = MeshPart.meshFromShape(
        Shape=cap,
        LinearDeflection=MESH_LINEAR_DEFL,
        AngularDeflection=MESH_ANGULAR_DEFL,
        Relative=False,
    )
    return cap, mesh, len(cells)


def build_perf_homing_keycap(solid_cells=None):
    """Build perforated-to-the-bevel honeycomb keycap (Micro-Bevel Crown + Solid Hex Prong Nodes,
    100% support-free, zero Choc V1 stem wedging).
    `solid_cells`: set of (row, col) lattice cells kept solid on the typing face:
      - Open center (default): {(0, -1), (0, 1)}
      - Middle filled (3-hex): {(0, -1), (0, 0), (0, 1)}
      - 7-hex fingertip pad:   {(0, -1), (0, 0), (0, 1), (1, -1), (1, 0), (-1, -1), (-1, 0)}"""
    if solid_cells is None:
        solid_cells = {(0, -1), (0, 1)}

    cap = make_floating_tile_body()
    clip_poly = rounded_rect_pts(
        CAP_W - 2 * PERF_RIM_MARGIN,
        CAP_H - 2 * PERF_RIM_MARGIN,
        max(0.4, CAP_CORNER_R - PERF_RIM_MARGIN * 0.5),
        segs=6,
    )
    pitch = PERF_HEX_RADIUS * math.sqrt(3.0) + PERF_HEX_WALL
    dy = pitch * math.sqrt(3.0) / 2.0

    def hex_pts(cx, cy):
        return [
            (cx + PERF_HEX_RADIUS * math.cos(math.radians(60 * k + 30)),
             cy + PERF_HEX_RADIUS * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ]

    cuts = []
    open_inner_centers = []
    for row in range(-5, 6):
        y = row * dy
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-5, 6):
            if (row, col) in solid_cells:
                continue
            x = col * pitch + x_shift
            clipped = clip_polygon_convex(hex_pts(x, y), clip_poly)
            if len(clipped) < 3 or poly_area(clipped) < PERF_MIN_CELL_AREA:
                continue
            cxs = [p[0] for p in clipped]
            cys = [p[1] for p in clipped]
            if (max(cxs) - min(cxs)) >= PERF_MIN_CELL_SPAN and (max(cys) - min(cys)) >= PERF_MIN_CELL_SPAN:
                cuts.append(
                    Part.Face(wire_from_pts_2d(ensure_ccw(clipped), -0.3))
                    .extrude(Vector(0.0, 0.0, TILE_THICKNESS + 0.6))
                )
                if abs(x) < STEM_ISLAND_W / 2.0 + PERF_HEX_RADIUS and abs(y) < STEM_ISLAND_H / 2.0 + PERF_HEX_RADIUS:
                    open_inner_centers.append((x, y))
    cap = cap.cut(Part.makeCompound(cuts))

    # Flat 0.60 mm central standoff pad + zero-wedge Choc V1 prongs; re-punch any open cells overlapping the pad
    pad_wire = make_rounded_rect_wire(STEM_ISLAND_W, STEM_ISLAND_H, STEM_ISLAND_R, TILE_THICKNESS)
    pad = Part.Face(pad_wire).extrude(Vector(0.0, 0.0, STEM_STANDOFF_H))
    cap = cap.fuse([pad, make_choc_prong(-PRONG_PITCH / 2.0), make_choc_prong(+PRONG_PITCH / 2.0)])
    if open_inner_centers:
        re_cuts = [
            Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy)), -0.3))
            .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H + 0.6))
            for cx, cy in open_inner_centers
        ]
        cap = cap.cut(Part.makeCompound(re_cuts))
    cap = cap.removeSplitter()

    mesh = MeshPart.meshFromShape(
        Shape=cap,
        LinearDeflection=MESH_LINEAR_DEFL,
        AngularDeflection=MESH_ANGULAR_DEFL,
        Relative=False,
    )
    return cap, mesh, len(cuts)


def build_extreme_chamfer_bite_keycap(solid_cells=None):
    """Extreme A: Chamfer-Bite Honeycomb — hexes cut 0.37 mm deep into the 0.85 mm 45-deg bevel
    while preserving a continuous 0.48 mm closed outer rim (17.80 x 17.80 mm, 0 overhangs, 0 bridges)."""
    if solid_cells is None:
        solid_cells = {(0, -1), (0, 1)}

    cap = make_floating_tile_body(top_chamfer=0.85)
    rim = 0.48
    clip_poly = rounded_rect_pts(
        CAP_W - 2 * rim, CAP_H - 2 * rim,
        max(0.4, CAP_CORNER_R - rim * 0.5), segs=6,
    )
    pitch = PERF_HEX_RADIUS * math.sqrt(3.0) + PERF_HEX_WALL
    dy = pitch * math.sqrt(3.0) / 2.0

    def hex_pts(cx, cy):
        return [
            (cx + PERF_HEX_RADIUS * math.cos(math.radians(60 * k + 30)),
             cy + PERF_HEX_RADIUS * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ]

    cuts, open_inner_centers = [], []
    for row in range(-5, 6):
        y = row * dy
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-5, 6):
            if (row, col) in solid_cells:
                continue
            x = col * pitch + x_shift
            clipped = clip_polygon_convex(hex_pts(x, y), clip_poly)
            if len(clipped) < 3 or poly_area(clipped) < 1.4:
                continue
            cxs = [p[0] for p in clipped]
            cys = [p[1] for p in clipped]
            if (max(cxs) - min(cxs)) >= 0.85 and (max(cys) - min(cys)) >= 0.85:
                cuts.append(
                    Part.Face(wire_from_pts_2d(ensure_ccw(clipped), -0.3))
                    .extrude(Vector(0.0, 0.0, TILE_THICKNESS + 0.6))
                )
                if abs(x) < STEM_ISLAND_W / 2.0 + PERF_HEX_RADIUS and abs(y) < STEM_ISLAND_H / 2.0 + PERF_HEX_RADIUS:
                    open_inner_centers.append((x, y))
    cap = cap.cut(Part.makeCompound(cuts))

    pad = Part.Face(make_rounded_rect_wire(STEM_ISLAND_W, STEM_ISLAND_H, STEM_ISLAND_R, TILE_THICKNESS)).extrude(Vector(0.0, 0.0, STEM_STANDOFF_H))
    cap = cap.fuse([pad, make_choc_prong(-PRONG_PITCH / 2.0), make_choc_prong(+PRONG_PITCH / 2.0)])
    if open_inner_centers:
        re_cuts = [
            Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy)), -0.3))
            .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H + 0.6))
            for cx, cy in open_inner_centers
        ]
        cap = cap.cut(Part.makeCompound(re_cuts))
    cap = cap.removeSplitter()

    mesh = MeshPart.meshFromShape(Shape=cap, LinearDeflection=MESH_LINEAR_DEFL, AngularDeflection=MESH_ANGULAR_DEFL, Relative=False)
    return cap, mesh, len(cuts)


def build_extreme_edge_breach_keycap(solid_cells=None):
    """Extreme B: Full 4-Edge Breach Honeycomb — zero outer frame; unclipped honeycomb breaches
    symmetrically through all 4 outer edges of the 17.80 x 17.80 mm tile as 1 solid manifold shell."""
    if solid_cells is None:
        solid_cells = {(0, -1), (0, 1)}

    cap = make_floating_tile_body(top_chamfer=TOP_CHAMFER)
    r, wall = PERF_HEX_RADIUS, 0.90  # 0.90 mm struts for rigid open-edge crenellations
    pitch = r * math.sqrt(3.0) + wall
    dy = pitch * math.sqrt(3.0) / 2.0

    def hex_pts(cx, cy):
        return [
            (cx + r * math.cos(math.radians(60 * k + 30)),
             cy + r * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ]

    cuts, open_inner_centers = [], []
    for row in range(-4, 5):
        y = row * dy
        x_shift = (pitch / 2.0) if (row % 2 != 0) else 0.0
        for col in range(-4, 5):
            if (row, col) in solid_cells:
                continue
            x = col * pitch + x_shift
            if abs(x) > 9.6 or abs(y) > 9.9:
                continue
            if abs(x) > 7.8 and abs(y) > 7.8:
                continue
            cuts.append(
                Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(x, y)), -0.3))
                .extrude(Vector(0.0, 0.0, TILE_THICKNESS + 0.6))
            )
            if abs(x) < STEM_ISLAND_W / 2.0 + r and abs(y) < STEM_ISLAND_H / 2.0 + r:
                open_inner_centers.append((x, y))
    cap = cap.cut(Part.makeCompound(cuts))

    pad = Part.Face(make_rounded_rect_wire(STEM_ISLAND_W, STEM_ISLAND_H, STEM_ISLAND_R, TILE_THICKNESS)).extrude(Vector(0.0, 0.0, STEM_STANDOFF_H))
    cap = cap.fuse([pad, make_choc_prong(-PRONG_PITCH / 2.0), make_choc_prong(+PRONG_PITCH / 2.0)])
    if open_inner_centers:
        re_cuts = [
            Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy)), -0.3))
            .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H + 0.6))
            for cx, cy in open_inner_centers
        ]
        cap = cap.cut(Part.makeCompound(re_cuts))
    cap = cap.removeSplitter()
    if len(cap.Solids) > 1:
        cap = max(cap.Solids, key=lambda s: s.Volume)

    mesh = MeshPart.meshFromShape(Shape=cap, LinearDeflection=MESH_LINEAR_DEFL, AngularDeflection=MESH_ANGULAR_DEFL, Relative=False)
    return cap, mesh, len(cuts)


def build_extreme_rosette_keycap():
    """Extreme C: XL 7-Cell Hex-Silhouette Rosette — pure 7-cell closed beveled honeycomb outer perimeter
    (18.60 x 18.04 mm, pitch=5.95 mm, 1.35 mm inner ribs + 1.05 mm outer walls, cradles locked to x=+-2.85 mm)."""
    wall = 1.35
    pitch = 5.95
    r_in = (pitch - wall) / math.sqrt(3.0)
    outer_wall = 1.05
    r_out = (pitch - wall + 2.0 * outer_wall) / math.sqrt(3.0)
    dy = pitch * math.sqrt(3.0) / 2.0

    def hex_pts(cx, cy, rad):
        return [
            (cx + rad * math.cos(math.radians(60 * k + 30)),
             cy + rad * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ]

    centers = [
        (0.0, 0.0),
        (-pitch, 0.0), (pitch, 0.0),
        (-pitch / 2.0,  dy), (pitch / 2.0,  dy),
        (-pitch / 2.0, -dy), (pitch / 2.0, -dy),
    ]
    prisms = []
    for cx, cy in centers:
        w0 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out - 0.55)), 0.0)
        w1 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out)),        0.55)
        w2 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out)),        TILE_THICKNESS - BOT_CHAMFER)
        w3 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out - 0.20)), TILE_THICKNESS)
        prisms.append(Part.makeLoft([w0, w1, w2, w3], True, True))
    cap = prisms[0].fuse(prisms[1:])

    holes = [
        Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_in)), -0.3)).extrude(Vector(0.0, 0.0, TILE_THICKNESS + 0.6))
        for cx, cy in centers
    ]
    cap = cap.cut(Part.makeCompound(holes))

    cradles = [
        Part.Face(make_rounded_rect_wire(1.90, 3.80, 0.45, 0.0, cx=sx * PRONG_PITCH / 2.0, cy=0.0))
        .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H))
        for sx in (-1.0, 1.0)
    ]
    re_cut = Part.makeCompound([
        Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_in)), -0.3))
        .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H + 0.6))
        for cx, cy in ((0.0, 0.0), (-pitch, 0.0), (pitch, 0.0))
    ])
    cap = cap.fuse(cradles + [make_choc_prong(-PRONG_PITCH / 2.0), make_choc_prong(+PRONG_PITCH / 2.0)]).cut(re_cut).removeSplitter()

    mesh = MeshPart.meshFromShape(Shape=cap, LinearDeflection=MESH_LINEAR_DEFL, AngularDeflection=MESH_ANGULAR_DEFL, Relative=False)
    return cap, mesh, len(centers)


def build_extreme_cluster23_keycap():
    """Extreme D: 23-Cell Full Hex Cluster — 100% closed beveled hexagons filling all 4 corners
    (18.24 x 17.06 mm, safe on all 29 keys including Col-5 niceview tower), 2 solid hex prong nodes + open center hex."""
    r_in = 1.52
    wall = 0.84
    outer_wall = 0.86
    pitch = r_in * math.sqrt(3.0) + wall
    r_out = (r_in * math.sqrt(3.0) + 2.0 * outer_wall) / math.sqrt(3.0)
    dy = pitch * math.sqrt(3.0) / 2.0

    def hex_pts(cx, cy, rad):
        return [
            (cx + rad * math.cos(math.radians(60 * k + 30)),
             cy + rad * math.sin(math.radians(60 * k + 30)))
            for k in range(6)
        ]

    cells = []
    for row in (-2, -1, 0, 1, 2):
        y = row * dy
        xs = (pitch / 2.0) if (row % 2 != 0) else 0.0
        cols = range(-2, 2) if (row % 2 != 0) else range(-2, 3)
        for col in cols:
            cells.append((row, col, col * pitch + xs, y))

    prisms = []
    for row, col, cx, cy in cells:
        w0 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out - 0.50)), 0.0)
        w1 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out)),        0.50)
        w2 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out)),        TILE_THICKNESS - BOT_CHAMFER)
        w3 = wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_out - 0.20)), TILE_THICKNESS)
        prisms.append(Part.makeLoft([w0, w1, w2, w3], True, True))
    cap = prisms[0].fuse(prisms[1:])

    solid_cells = {(0, -1), (0, 1)}
    holes = [
        Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_in)), -0.3)).extrude(Vector(0.0, 0.0, TILE_THICKNESS + 0.6))
        for row, col, cx, cy in cells if (row, col) not in solid_cells
    ]
    cap = cap.cut(Part.makeCompound(holes))

    pad = Part.Face(make_rounded_rect_wire(STEM_ISLAND_W, STEM_ISLAND_H, STEM_ISLAND_R, TILE_THICKNESS)).extrude(Vector(0.0, 0.0, STEM_STANDOFF_H))
    re_cuts = [
        Part.Face(wire_from_pts_2d(ensure_ccw(hex_pts(cx, cy, r_in)), -0.3))
        .extrude(Vector(0.0, 0.0, TILE_THICKNESS + STEM_STANDOFF_H + 0.6))
        for row, col, cx, cy in cells
        if (row, col) not in solid_cells and abs(cx) < 6.0 and abs(cy) < 4.0
    ]
    cap = cap.fuse([pad, make_choc_prong(-PRONG_PITCH / 2.0), make_choc_prong(+PRONG_PITCH / 2.0)]).cut(Part.makeCompound(re_cuts)).removeSplitter()

    mesh = MeshPart.meshFromShape(Shape=cap, LinearDeflection=MESH_LINEAR_DEFL, AngularDeflection=MESH_ANGULAR_DEFL, Relative=False)
    return cap, mesh, len(holes)


def export_cap(label, shape, mesh, n_cells, out_path):
    mesh.write(out_path)
    vol_cm3 = shape.Volume / 1000.0
    print(
        f"[{label:16s}] {out_path} | cells={n_cells} | "
        f"vol={vol_cm3:.3f} cm3 (~{vol_cm3 * 1.24:.2f}g PLA) | "
        f"valid={shape.isValid()} | mesh_solid={mesh.isSolid()}"
    )


def main():
    s_std, m_std, c_std = build_ghost_hex_keycap(SKIN_STANDARD, homing=False)
    export_cap("ghost-hex-0.40mm", s_std, m_std, c_std, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex.stl"))

    s_br, m_br, c_br = build_ghost_hex_keycap(SKIN_BRIGHT, homing=False)
    export_cap("ghost-hex-0.30mm", s_br, m_br, c_br, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_bright.stl"))

    s_hm, m_hm, c_hm = build_ghost_hex_keycap(SKIN_STANDARD, homing=True)
    export_cap("ghost-hex-homing", s_hm, m_hm, c_hm, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing.stl"))

    s_pf, m_pf, c_pf = build_perf_homing_keycap({(0, -1), (0, 1)})
    export_cap("perf-open-ctr", s_pf, m_pf, c_pf, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf.stl"))

    s_c3, m_c3, c_c3 = build_perf_homing_keycap({(0, -1), (0, 0), (0, 1)})
    export_cap("perf-center3", s_c3, m_c3, c_c3, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_center3.stl"))

    s_i7, m_i7, c_i7 = build_perf_homing_keycap({(0, -1), (0, 0), (0, 1), (1, -1), (1, 0), (-1, -1), (-1, 0)})
    export_cap("perf-island7", s_i7, m_i7, c_i7, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_island7.stl"))

    # Export 6-cap 3x2 test sampler (top: smooth/bright/homing-ring; bottom: perf-open/perf-center3/perf-island7)
    sampler = Mesh.Mesh()
    for dx, dy, m_src in (
        (-21.0, +10.5, m_std), (0.0, +10.5, m_br), (+21.0, +10.5, m_hm),
        (-21.0, -10.5, m_pf),  (0.0, -10.5, m_c3), (+21.0, -10.5, m_i7),
    ):
        mc = m_src.copy()
        mc.translate(dx, dy, 0.0)
        sampler.addMesh(mc)
    sampler_path = os.path.join(OUT_DIR, "ufle_keycap_sampler.stl")
    sampler.write(sampler_path)
    tot_vol = (s_std.Volume + s_br.Volume + s_hm.Volume + s_pf.Volume + s_c3.Volume + s_i7.Volume) / 1000.0
    print(f"[{'sampler-6x':16s}] {sampler_path} | total vol={tot_vol:.3f} cm3 (~{tot_vol * 1.24:.2f}g PLA)")

    # Extreme edge perforated variants + 3-cap extreme sampler
    s_ch, m_ch, c_ch = build_extreme_chamfer_bite_keycap()
    export_cap("ext-chamfer-bite", s_ch, m_ch, c_ch, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_chamfer.stl"))

    s_ed, m_ed, c_ed = build_extreme_edge_breach_keycap()
    export_cap("ext-edge-breach", s_ed, m_ed, c_ed, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_edge.stl"))

    s_ro, m_ro, c_ro = build_extreme_rosette_keycap()
    export_cap("ext-xl-rosette", s_ro, m_ro, c_ro, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_rosette.stl"))

    s_c23, m_c23, c_c23 = build_extreme_cluster23_keycap()
    export_cap("ext-cluster23", s_c23, m_c23, c_c23, os.path.join(OUT_DIR, "ufle_keycap_ghost_hex_homing_perf_cluster23.stl"))

    ext_sampler = Mesh.Mesh()
    for dx, dy, m_src in (
        (-11.0, +11.0, m_ch), (+11.0, +11.0, m_ed),
        (-11.0, -11.0, m_ro), (+11.0, -11.0, m_c23),
    ):
        mc = m_src.copy()
        mc.translate(dx, dy, 0.0)
        ext_sampler.addMesh(mc)
    ext_sampler_path = os.path.join(OUT_DIR, "ufle_keycap_extreme_sampler.stl")
    ext_sampler.write(ext_sampler_path)
    ext_vol = (s_ch.Volume + s_ed.Volume + s_ro.Volume + s_c23.Volume) / 1000.0
    print(f"[{'ext-sampler-4x':16s}] {ext_sampler_path} | total vol={ext_vol:.3f} cm3 (~{ext_vol * 1.24:.2f}g PLA)")


if __name__ in ("__main__", os.path.splitext(os.path.basename(__file__))[0]):
    main()
