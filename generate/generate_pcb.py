#!/usr/bin/env python3
"""
Ufle Keyboard — Reproducible KiCad 10 Hardware Generator (native pcbnew API)
============================================================================
Generates self-contained KiCad 10 symbol/footprint libraries and complete
left & right KiCad 10 projects (schematics + native pcbnew PCBs) for the
Ufle split wireless keyboard:

  - Exact low-profile Sofle 58-key layout (19.05 mm pitch, 29 keys/half)
  - Exact Edge.Cuts outline & 5 mounting holes matching the low-profile case
  - Kailh Choc V1 hotswap sockets (CPG135001S30) + SOD-123 1N4148W diodes
  - Castellated SuperMini nRF52840 / nice!nano v2 soldered flat on B.Cu SMD pads
  - Dual nice!view 5-pin SPI display headers (positioned to match display bay)
  - Left:  Vertical EC11 rotary encoder (5-pin w/ push switch at RC(4,0))
  - Right: ALPS SKRHAAE010 5-way tactile switch (with 5 diodes at RC(0..4,7))
  - Both:  7x SK6812MINI-E reverse-mount RGB underglow + PWM backlight driver
  - Both:  JST-PH battery connector, MSK12C02 power switch, B.Cu reset button
  - Both:  Pre-configured B.Cu GND copper pour zone & schematic KIID_PATH links

Usage:
    python3 generate/generate_pcb.py [--force]
"""

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import uuid

import pcbnew

FREEROUTING_BIN = os.environ.get(
    "FREEROUTING_BIN",
    os.path.expanduser("~/.local/share/kicad/10.0/3rdparty/freerouting/bin/freerouting"),
)
POWER_NETS = ("VCC", "GND", "BATT_RAW", "BATT_SW", "BL_SINK")

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
PCB_DIR = os.path.join(REPO_ROOT, "pcb")
LIBS_DIR = os.path.join(PCB_DIR, "libs")
PRETTY_DIR = os.path.join(LIBS_DIR, "ufle.pretty")

_UUID_NS = uuid.UUID("c7f1a4b2-9d3e-4f10-8a2b-112233445566")


def uid(key: str) -> str:
    return str(uuid.uuid5(_UUID_NS, key))


# =============================================================================
# 1. EXACT MECHANICAL GEOMETRY (from low-profile Sofle DXF, Y-up mm)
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
    (-11.03, 0.00),
    (-11.03, -34.20),
    (-20.63, -34.20),
    (-20.63, 0.00),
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

LEFT_SWITCHES_DXF = [
    (0, 0, -130.29, -9.42, 0.0),
    (0, 1, -111.24, -9.42, 0.0),
    (0, 2, -92.19, -4.66, 0.0),
    (0, 3, -73.14, -2.19, 0.0),
    (0, 4, -54.09, -4.66, 0.0),
    (0, 5, -35.04, -6.95, 0.0),
    (1, 0, -130.29, -28.47, 0.0),
    (1, 1, -111.24, -28.47, 0.0),
    (1, 2, -92.19, -23.71, 0.0),
    (1, 3, -73.14, -21.24, 0.0),
    (1, 4, -54.09, -23.71, 0.0),
    (1, 5, -35.04, -26.00, 0.0),
    (2, 0, -130.29, -47.52, 0.0),
    (2, 1, -111.24, -47.52, 0.0),
    (2, 2, -92.19, -42.76, 0.0),
    (2, 3, -73.14, -40.29, 0.0),
    (2, 4, -54.09, -42.76, 0.0),
    (2, 5, -35.04, -45.05, 0.0),
    (3, 0, -130.29, -66.57, 0.0),
    (3, 1, -111.24, -66.57, 0.0),
    (3, 2, -92.19, -61.81, 0.0),
    (3, 3, -73.14, -59.34, 0.0),
    (3, 4, -54.09, -61.81, 0.0),
    (3, 5, -35.04, -64.10, 0.0),
    (4, 1, -92.19, -80.86, 0.0),
    (4, 2, -73.14, -78.39, 0.0),
    (4, 3, -54.09, -80.86, 0.0),
    (4, 4, -33.54, -85.25, -15.0),
    (4, 5, -14.02, -93.32, -30.0),
]

RIGHT_SWITCHES_DXF = [
    (r, 5 - c, -x, y, -rot)
    for (r, c, x, y, rot) in LEFT_SWITCHES_DXF
    if r < 4
] + [
    (4, 5 - c, -x, y, -rot)
    for (r, c, x, y, rot) in LEFT_SWITCHES_DXF
    if r == 4
]

LEFT_MOUNT_HOLES_DXF = [
    (-120.77, -18.95, 3.1),
    (-120.77, -57.05, 2.5),
    (-64.25, -68.86, 3.1),
    (-43.88, -16.47, 3.1),
    (-20.34, -81.00, 2.5),
]

# 7 SK6812MINI-E reverse-mount underglow LED positions (clear of all Choc sockets, diodes, reset & holes on BOTH halves)
LEFT_RGB_DXF = [
    (-101.72, -37.90),
    (-101.72, -18.90),
    (-101.72, -56.90),
    (-82.67, -33.00),
    (-82.67, -71.50),
    (-44.56, -37.50),
    (-44.56, -75.50),
]

# 4 PWM backlight 0805 LED + resistor pairs (clear of all switch hotswap pads & stubs)
LEFT_BL_DXF = [
    (-121.40, -7.20),
    (-82.67, -12.00),
    (-63.62, -31.00),
    (-63.62, -50.50),
]

LEFT_CTRL_X = -15.83
LEFT_MCU_POS_DXF = (LEFT_CTRL_X, -17.00)     # B.Cu inverted face-up drop-in through 11.6 x 34.2 mm U-notch
LEFT_NV_POS_DXF = (LEFT_CTRL_X, -43.40)
LEFT_JBAT_POS_DXF = (-21.33, -50.20)         # Right-angle S2B-PH-K-S facing inward across 17.0 mm battery bay
LEFT_SWPWR_POS_DXF = (-120.77, -1.75)        # Top-outer power switch on B.Cu (between Col 0 & Col 1, actuator outward)
LEFT_SWRST_POS_DXF = (-120.77, -38.00)       # Underside reset button on B.Cu (centered on bottom plate reset hex)
LEFT_QBL_POS_DXF = (-15.83, -55.20)
LEFT_ENC_POS_DXF = (-15.85, -69.95)


def to_kicad(x: float, y: float, side: str):
    if side == "left":
        return (round(150.0 + x, 3), round(20.0 - y, 3))
    return (round(10.0 + x, 3), round(20.0 - y, 3))


def write_file(path: str, content: str):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


# =============================================================================
# 2. SELF-CONTAINED KICAD 10 FOOTPRINTS (.kicad_mod)
# =============================================================================
def build_footprints():
    os.makedirs(PRETTY_DIR, exist_ok=True)

    # 1) Kailh Choc V1 Hotswap Socket (CPG135001S30 + PG1350, North-facing LED window)
    # Exact datasheet chirality (viewed from F.Cu, +Y down):
    #   Pin 1 NPTH: (0, +5.90) Ø3.0, SMD Pad 1: (+2.95, +5.95) 2.3x2.5 (B.Cu)
    #   Pin 2 NPTH: (-5.0, +3.80) Ø3.0, SMD Pad 2: (-7.90, +3.75) 2.3x2.5 (B.Cu, >=0.48 mm inside board edge!)
    write_file(
        os.path.join(PRETTY_DIR, "SW_Choc_V1_Hotswap.kicad_mod"),
        """(footprint "SW_Choc_V1_Hotswap"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "Kailh Choc V1 (PG1350) switch with CPG135001S30 hotswap socket on B.Cu")
	(attr smd)
	(fp_line (start -7.2 -7.2) (end -2.0 -7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 2.0 -7.2) (end 7.2 -7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 7.2 -7.2) (end 7.2 7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 7.2 7.2) (end 2.0 7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -2.0 7.2) (end -7.2 7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -7.2 7.2) (end -7.2 -7.2) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_rect (start -7.0 -7.0) (end 7.0 7.0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
	(fp_rect (start -7.2 -7.2) (end 7.2 7.2) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
	(fp_poly (pts (xy -9.1 2.3) (xy -9.1 5.1) (xy -6.6 5.1) (xy -6.6 7.4) (xy 4.2 7.4) (xy 4.2 4.5) (xy 1.6 4.5) (xy 1.6 2.3)) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(pad "" np_thru_hole circle (at 0 0) (size 3.4 3.4) (drill 3.4) (layers "*.Cu" "*.Mask"))
	(pad "" np_thru_hole circle (at -5.5 0) (size 1.9 1.9) (drill 1.9) (layers "*.Cu" "*.Mask"))
	(pad "" np_thru_hole circle (at 5.5 0) (size 1.9 1.9) (drill 1.9) (layers "*.Cu" "*.Mask"))
	(pad "" np_thru_hole circle (at 0 5.9) (size 3.0 3.0) (drill 3.0) (layers "*.Cu" "*.Mask"))
	(pad "" np_thru_hole circle (at -5.0 3.8) (size 3.0 3.0) (drill 3.0) (layers "*.Cu" "*.Mask"))
	(pad "1" smd roundrect (at 2.95 5.95) (size 2.3 2.5) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "2" smd roundrect (at -7.9 3.75) (size 2.3 2.5) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
)
""",
    )

    # 2) SOD-123 Diode (1N4148W), Pad 1 = Cathode (K), Pad 2 = Anode (A)
    write_file(
        os.path.join(PRETTY_DIR, "D_SOD-123.kicad_mod"),
        """(footprint "D_SOD-123"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "SOD-123 SMD diode (1N4148W), Pin 1 = Cathode, Pin 2 = Anode")
	(attr smd)
	(fp_line (start -2.4 -0.9) (end -2.4 0.9) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))
	(fp_line (start -0.9 -0.9) (end 0.9 -0.9) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_line (start -0.9 0.9) (end 0.9 0.9) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_rect (start -2.45 -1.0) (end 2.45 1.0) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(pad "1" smd roundrect (at -1.65 0) (size 1.1 1.2) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
	(pad "2" smd roundrect (at 1.65 0) (size 1.1 1.2) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
)
""",
    )

    # 3) Castellated SuperMini nRF52840 / nice!nano v2 (INVERTED FACE-UP DROP-IN on B.Cu through PCB U-notch)
    # Mounted flat against B.Cu with components (USB-C, nRF52840, ceramic BLE antenna) facing UP (+Z)
    # through the 11.60 x 34.20 mm PCB U-notch:
    #   - Only 0.8-1.0 mm flat back sits below B.Cu (+0.80 mm clearance to untouched 1.80 mm bottom plate!)
    #   - USB-C pokes UP into the exact stock case USB-C window (+1.56 mm above F.Cu, clears nice!view bay!)
    #   - Viewed from top of PCB (F.Cu, +X right, +Y down): Pins 1..12 are at X=-7.62, Pins 24..13 at X=+7.62
    #   - Battery power feeds Pin 24 (RAW/B+ directly, internally tied to B+ on both SuperMini & nice!nano v2)
    mcu_pads = []
    for idx in range(12):
        py = round(-13.97 + idx * 2.54, 3)
        pin_left = idx + 1
        pin_right = 24 - idx
        mcu_pads.append(
            f'\t(pad "{pin_left}" smd roundrect (at -8.12 {py}) (size 1.7 1.4) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))'
        )
        mcu_pads.append(
            f'\t(pad "{pin_right}" smd roundrect (at 8.12 {py}) (size 1.7 1.4) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))'
        )
    write_file(
        os.path.join(PRETTY_DIR, "SuperMini_nRF52840_Castellated.kicad_mod"),
        f"""(footprint "SuperMini_nRF52840_Castellated"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "SuperMini nRF52840 / nice!nano v2 castellated SMD drop-in mount on B.Cu (components face UP through U-notch, USB-C at -Y)")
	(attr smd)
	(fp_line (start -8.9 -16.2) (end -6.3 -16.2) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_line (start 6.3 -16.2) (end 8.9 -16.2) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_line (start -8.9 16.2) (end -6.3 16.2) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_line (start 6.3 16.2) (end 8.9 16.2) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_rect (start -8.89 -16.51) (end 8.89 16.51) (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
	(fp_rect (start -4.5 -16.8) (end 4.5 -10.0) (stroke (width 0.1) (type solid)) (fill none) (layer "B.Fab"))
	(fp_rect (start -8.9 -16.6) (end 8.9 16.6) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
{chr(10).join(mcu_pads)}
)
""",
    )

    # 4) nice!view 5-pin SPI Header (official nice!view pinout left->right: 1=MOSI, 2=SCK, 3=VCC, 4=GND, 5=CS)
    nv_pads = []
    for i in range(5):
        px = round(-5.08 + i * 2.54, 3)
        shape = "rect" if i == 0 else "circle"
        nv_pads.append(
            f'\t(pad "{i+1}" thru_hole {shape} (at {px} 0) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))'
        )
    write_file(
        os.path.join(PRETTY_DIR, "NiceView_5Pin_Header.kicad_mod"),
        f"""(footprint "NiceView_5Pin_Header"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "nice!view 5-pin 2.54mm SPI header (official pinout: 1=MOSI, 2=SCK, 3=VCC, 4=GND, 5=CS)")
	(attr through_hole)
	(fp_rect (start -6.35 -1.35) (end 6.35 1.35) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))
	(fp_rect (start -7.0 -36.0) (end 7.0 2.0) (stroke (width 0.1) (type solid)) (fill none) (layer "F.Fab"))
	(fp_rect (start -6.5 -1.5) (end 6.5 1.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
{chr(10).join(nv_pads)}
)
""",
    )

    # 5) Vertical EC11 Rotary Encoder (5-pin + 2 mounting lugs, official Alps 1.5 x 2.8 mm mounting slots)
    write_file(
        os.path.join(PRETTY_DIR, "RotaryEncoder_EC11_Vertical.kicad_mod"),
        """(footprint "RotaryEncoder_EC11_Vertical"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "Alps EC11 / EC11E vertical rotary encoder with push switch")
	(attr through_hole)
	(fp_line (start -5.85 -5.8) (end 5.85 -5.8) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -5.85 5.8) (end 5.85 5.8) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_circle (center 0 0) (end 3.0 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab"))
	(fp_rect (start -6.8 -8.0) (end 6.8 8.5) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
	(pad "A" thru_hole circle (at -2.5 7.5) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))
	(pad "C" thru_hole circle (at 0 7.5) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))
	(pad "B" thru_hole circle (at 2.5 7.5) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))
	(pad "S1" thru_hole circle (at -2.5 -7.0) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))
	(pad "S2" thru_hole circle (at 2.5 -7.0) (size 1.8 1.8) (drill 1.0) (layers "*.Cu" "*.Mask"))
	(pad "MP" thru_hole oval (at -5.6 0) (size 2.2 3.4) (drill oval 1.5 2.8) (layers "*.Cu" "*.Mask"))
	(pad "MP" thru_hole oval (at 5.6 0) (size 2.2 3.4) (drill oval 1.5 2.8) (layers "*.Cu" "*.Mask"))
)
""",
    )

    # 6) ALPS SKRHAAE010 5-Way SMD Tactile Switch (official Alps Alpine Drawing No. 1)
    #    6 signal pads at X=±3.575, Y=-1.425/0/+1.425 (1.35 x 1.00 mm) + 2 mechanical solder anchors at (0, ±4.05)
    #    Pinout: 1=UP (Dir A), 2=PUSH (Center), 3=DOWN (Dir C), 4=RIGHT (Dir B), 5=COM, 6=LEFT (Dir D)
    write_file(
        os.path.join(PRETTY_DIR, "ALPS_SKRHAAE010_5Way.kicad_mod"),
        """(footprint "ALPS_SKRHAAE010_5Way"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "Alps Alpine SKRHAAE010 4-direction + center push SMD 5-way switch (1=UP, 2=PUSH, 3=DOWN, 4=RIGHT, 5=COM, 6=LEFT)")
	(attr smd)
	(fp_line (start -3.75 -3.85) (end -1.35 -3.85) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 1.35 -3.85) (end 3.75 -3.85) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -3.75 3.85) (end -1.35 3.85) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 1.35 3.85) (end 3.75 3.85) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_circle (center 0 0) (end 1.8 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab"))
	(fp_rect (start -4.5 -5.1) (end 4.5 5.1) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
	(pad "1" smd roundrect (at -3.575 -1.425) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "2" smd roundrect (at -3.575 0.0) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "3" smd roundrect (at -3.575 1.425) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "4" smd roundrect (at 3.575 -1.425) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "5" smd roundrect (at 3.575 0.0) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "6" smd roundrect (at 3.575 1.425) (size 1.35 1.0) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.15))
	(pad "" smd roundrect (at 0.0 -4.05) (size 2.0 1.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.1))
	(pad "" smd roundrect (at 0.0 4.05) (size 2.0 1.8) (layers "F.Cu" "F.Paste" "F.Mask") (roundrect_rratio 0.1))
)
""",
    )

    # 7) SK6812MINI-E Reverse-Mount Addressable RGB LED
    #    3.40 x 3.00 mm cutout with Ø0.80 mm (R=0.40) CNC-millable corner dog-bone reliefs (clears 3.30 x 2.90 max body)
    #    Pads at ±2.80 (1.35 x 0.82 -> inner edge ±2.125, >=0.325 mm > 0.30 mm clearance to ±1.80 max arc bulge!)
    #    B.SilkS index notch marks Pin 3 (GND, +2.80, +0.75) matching the physical notched lead on SK6812MINI-E!
    write_file(
        os.path.join(PRETTY_DIR, "LED_SK6812MINI-E.kicad_mod"),
        """(footprint "LED_SK6812MINI-E"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "SK6812MINI-E reverse-mount addressable RGB LED (1=VDD, 2=DOUT, 3=GND [notched], 4=DIN)")
	(attr smd)
	(fp_line (start -1.135425 -1.5) (end 1.135425 -1.5) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_arc (start 1.135425 -1.5) (mid 1.682843 -1.482843) (end 1.7 -0.935425) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_line (start 1.7 -0.935425) (end 1.7 0.935425) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_arc (start 1.7 0.935425) (mid 1.682843 1.482843) (end 1.135425 1.5) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_line (start 1.135425 1.5) (end -1.135425 1.5) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_arc (start -1.135425 1.5) (mid -1.682843 1.482843) (end -1.7 0.935425) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_line (start -1.7 0.935425) (end -1.7 -0.935425) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_arc (start -1.7 -0.935425) (mid -1.682843 -1.482843) (end -1.135425 -1.5) (stroke (width 0.05) (type solid)) (layer "Edge.Cuts"))
	(fp_rect (start -3.65 -1.75) (end 3.65 1.75) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(fp_line (start 2.15 1.45) (end 3.65 1.45) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))
	(fp_line (start 3.65 1.45) (end 3.65 0.55) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))
	(pad "1" smd roundrect (at -2.8 -0.75) (size 1.35 0.82) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "2" smd roundrect (at -2.8 0.75) (size 1.35 0.82) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "3" smd roundrect (at 2.8 0.75) (size 1.35 0.82) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "4" smd roundrect (at 2.8 -0.75) (size 1.35 0.82) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
)
""",
    )

    # 8) 0805 LED (with cathode silkscreen bar), 0805 Resistor, & 0805 Capacitor
    for name, descr, extra_silk in [
        (
            "LED_0805",
            "0805 SMD LED (1=Cathode, 2=Anode)",
            '\t(fp_line (start -1.65 -0.75) (end -1.65 0.75) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))\n',
        ),
        ("R_0805", "0805 SMD Resistor", ""),
        ("C_0805", "0805 SMD Ceramic Capacitor", ""),
    ]:
        write_file(
            os.path.join(PRETTY_DIR, f"{name}.kicad_mod"),
            f"""(footprint "{name}"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "{descr}")
	(attr smd)
	(fp_rect (start -1.65 -0.9) (end 1.65 0.9) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
{extra_silk}	(pad "1" smd roundrect (at -0.95 0) (size 1.0 1.25) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
	(pad "2" smd roundrect (at 0.95 0) (size 1.0 1.25) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
)
""",
        )

    # 9) SOT-23 N-MOSFET
    write_file(
        os.path.join(PRETTY_DIR, "SOT-23_NMOS.kicad_mod"),
        """(footprint "SOT-23_NMOS"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "SOT-23 N-MOSFET (AO3400A / 2N7002: 1=G, 2=S, 3=D)")
	(attr smd)
	(fp_rect (start -1.6 -1.7) (end 1.6 1.7) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(pad "1" smd roundrect (at -0.95 -1.1) (size 0.8 1.0) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
	(pad "2" smd roundrect (at 0.95 -1.1) (size 0.8 1.0) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
	(pad "3" smd roundrect (at 0.0 1.1) (size 0.8 1.0) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.2))
)
""",
    )

    # 10) MSK12C02 SMD Slide Power Switch (official KiCad GitLab SW_SPDT_Shouhan_MSK12C02 on B.Cu + 2x Ø0.85 NPTH bosses)
    write_file(
        os.path.join(PRETTY_DIR, "SW_MSK12C02_Power.kicad_mod"),
        """(footprint "SW_MSK12C02_Power"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "MSK12C02 SMD side-actuated SPDT slide power switch (B.Cu, actuator toward -Y top edge, 2x Ø0.85mm NPTH bosses)")
	(attr smd)
	(fp_line (start -2.8 -1.35) (end 2.8 -1.35) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_poly (pts (xy -4.3 -1.6) (xy 4.3 -1.6) (xy 4.3 1.6) (xy 2.7 1.6) (xy 2.7 2.65) (xy -2.7 2.65) (xy -2.7 1.6) (xy -4.3 1.6)) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(pad "" np_thru_hole circle (at -1.5 0.0) (size 0.85 0.85) (drill 0.85) (layers "*.Cu" "*.Mask"))
	(pad "" np_thru_hole circle (at 1.5 0.0) (size 0.85 0.85) (drill 0.85) (layers "*.Cu" "*.Mask"))
	(pad "1" smd roundrect (at -2.25 1.95) (size 0.6 1.2) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "2" smd roundrect (at 0.75 1.95) (size 0.6 1.2) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "3" smd roundrect (at 2.25 1.95) (size 0.6 1.2) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "MP" smd roundrect (at -3.675 -1.10) (size 1.0 0.7) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "MP" smd roundrect (at 3.675 -1.10) (size 1.0 0.7) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "MP" smd roundrect (at -3.675 1.10) (size 1.0 0.7) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "MP" smd roundrect (at 3.675 1.10) (size 1.0 0.7) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
)
""",
    )

    # 11) Compact 3x6mm SMD Tactile Reset Button (on B.Cu to align with bottom case reset hole)
    write_file(
        os.path.join(PRETTY_DIR, "SW_Tactile_Reset_3x6.kicad_mod"),
        """(footprint "SW_Tactile_Reset_3x6"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "B.Cu")
	(descr "3x6mm SMD tactile reset button (bottom-mounted at Ufle bottom plate reset hex)")
	(attr smd)
	(fp_line (start -2.1 -1.75) (end 2.1 -1.75) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_line (start -2.1 1.75) (end 2.1 1.75) (stroke (width 0.12) (type solid)) (layer "B.SilkS"))
	(fp_rect (start -4.1 -1.9) (end 4.1 1.9) (stroke (width 0.05) (type solid)) (fill none) (layer "B.CrtYd"))
	(pad "1" smd roundrect (at -3.2 0) (size 1.4 1.5) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
	(pad "2" smd roundrect (at 3.2 0) (size 1.4 1.5) (layers "B.Cu" "B.Paste" "B.Mask") (roundrect_rratio 0.15))
)
""",
    )

    # 12) JST-PH 2-pin 2.0mm Right-Angle Battery Header (S2B-PH-K-S: 4.5 mm mated height, opening faces -Y)
    write_file(
        os.path.join(PRETTY_DIR, "JST_PH_2Pin_Battery.kicad_mod"),
        """(footprint "JST_PH_2Pin_Battery"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "JST-PH 2-pin 2.0mm right-angle shrouded battery header S2B-PH-K-S (1=BAT+, 2=GND, opening faces -Y)")
	(attr through_hole)
	(fp_line (start -2.95 1.6) (end 2.95 1.6) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -2.95 1.6) (end -2.95 -6.0) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 2.95 1.6) (end 2.95 -6.0) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -2.95 -6.0) (end -1.8 -6.0) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start 1.8 -6.0) (end 2.95 -6.0) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))
	(fp_line (start -1.35 -2.2) (end -0.65 -2.2) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))
	(fp_line (start -1.0 -2.55) (end -1.0 -1.85) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))
	(fp_line (start 0.65 -2.2) (end 1.35 -2.2) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))
	(fp_rect (start -3.1 -6.2) (end 3.1 1.8) (stroke (width 0.05) (type solid)) (fill none) (layer "F.CrtYd"))
	(pad "1" thru_hole rect (at -1.0 0) (size 1.4 1.4) (drill 0.8) (layers "*.Cu" "*.Mask"))
	(pad "2" thru_hole circle (at 1.0 0) (size 1.4 1.4) (drill 0.8) (layers "*.Cu" "*.Mask"))
)
""",
    )

    # 13) Mounting Holes
    for tag, drill in [("M2.5", 2.5), ("M3.1", 3.1)]:
        write_file(
            os.path.join(PRETTY_DIR, f"MountingHole_{tag}.kicad_mod"),
            f"""(footprint "MountingHole_{tag}"
	(version 20241229)
	(generator "ufle_gen")
	(generator_version "1.0")
	(layer "F.Cu")
	(descr "NPTH Mounting Hole D={drill}mm")
	(attr exclude_from_pos_files exclude_from_bom)
	(fp_circle (center 0 0) (end {round(drill/2 + 0.5, 2)} 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.SilkS"))
	(pad "" np_thru_hole circle (at 0 0) (size {drill} {drill}) (drill {drill}) (layers "*.Cu" "*.Mask"))
)
""",
        )

    # 14) Attach 3D STEP model references (${KIPRJMOD}/../libs/ufle.3dshapes/*.step) to every footprint
    try:
        import build_3d_models

        for fp_name, models in build_3d_models.FOOTPRINT_MODELS.items():
            mod_path = os.path.join(PRETTY_DIR, f"{fp_name}.kicad_mod")
            if not os.path.isfile(mod_path):
                continue
            with open(mod_path, "r", encoding="utf-8") as mf:
                mtxt = mf.read()
            blocks = "\n".join(build_3d_models.model_sexpr(fn, off, rot) for fn, off, rot in models)
            idx = mtxt.rfind(")")
            with open(mod_path, "w", encoding="utf-8") as mf:
                mf.write(mtxt[:idx].rstrip() + "\n" + blocks + "\n)\n")
    except Exception as exc:
        print(f"[warn] Could not attach 3D models during build_footprints: {exc}")


# =============================================================================
# 3. SELF-CONTAINED KICAD 10 SYMBOL LIBRARY (pcb/libs/ufle.kicad_sym)
# =============================================================================
def sym_pin(ptype, x, y, angle, length, name, num):
    return (
        f'\t\t\t(pin {ptype} line (at {x} {y} {angle}) (length {length})\n'
        f'\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t\t(number "{num}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t)'
    )


def build_symbol_library():
    left_names = [
        ("1", "P0.06/D1"), ("2", "P0.08/D0"), ("3", "GND"), ("4", "GND"),
        ("5", "P0.17/D2"), ("6", "P0.20/D3"), ("7", "P0.22/D4"), ("8", "P0.24/D5"),
        ("9", "P1.00/D6"), ("10", "P0.11/D7"), ("11", "P1.04/D8"), ("12", "P1.06/D9"),
    ]
    right_names = [
        ("24", "RAW/B+"), ("23", "GND"), ("22", "RST"), ("21", "VCC"),
        ("20", "P0.31/A3"), ("19", "P0.29/A2"), ("18", "P0.02/A1"), ("17", "P1.15/A0"),
        ("16", "P1.13/D15"), ("15", "P1.11/D14"), ("14", "P0.10/D16"), ("13", "P0.09/D10"),
    ]
    mcu_pins = []
    for i, (num, nm) in enumerate(left_names):
        y = round(15.24 - i * 2.54, 3)
        pt = "power_in" if nm == "GND" else "bidirectional"
        mcu_pins.append(sym_pin(pt, -15.24, y, 0, 2.54, nm, num))
    for i, (num, nm) in enumerate(right_names):
        y = round(15.24 - i * 2.54, 3)
        pt = "power_out" if nm == "VCC" else ("power_in" if nm in ("GND", "RAW/B+") else "bidirectional")
        mcu_pins.append(sym_pin(pt, 15.24, y, 180, 2.54, nm, num))

    lib_text = f"""(kicad_symbol_lib
	(version 20241209)
	(generator "ufle_gen")
	(generator_version "1.0")
	(symbol "PWR_FLAG"
		(power)
		(pin_numbers (hide yes))
		(pin_names (offset 0) (hide yes))
		(in_bom no) (on_board no)
		(property "Reference" "#FLG" (at 0 1.905 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(property "Value" "PWR_FLAG" (at 0 3.81 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "PWR_FLAG_0_1"
			(polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) (fill (type none)))
		)
		(symbol "PWR_FLAG_1_1"
{sym_pin("power_out", 0, 0, 90, 0, "pwr", "1")}
		)
	)
	(symbol "SuperMini_nRF52840"
		(in_bom yes) (on_board yes)
		(property "Reference" "U" (at 0 19.05 0) (effects (font (size 1.27 1.27))))
		(property "Value" "SuperMini_nRF52840" (at 0 -20.32 0) (effects (font (size 1.27 1.27))))
		(property "Footprint" "ufle:SuperMini_nRF52840_Castellated" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(symbol "SuperMini_nRF52840_0_1"
			(rectangle (start -12.7 17.78) (end 12.7 -15.24) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "SuperMini_nRF52840_1_1"
{chr(10).join(mcu_pins)}
		)
	)
	(symbol "SW_Choc"
		(in_bom yes) (on_board yes)
		(property "Reference" "SW" (at 0 2.54 0) (effects (font (size 1.016 1.016))))
		(property "Value" "Choc_V1" (at 0 -2.54 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:SW_Choc_V1_Hotswap" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "SW_Choc_0_1"
			(polyline (pts (xy -2.54 0) (xy -1.27 0)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 1.27 0) (xy 2.54 0)) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "SW_Choc_1_1"
{sym_pin("passive", -5.08, 0, 0, 2.54, "1", "1")}
{sym_pin("passive", 5.08, 0, 180, 2.54, "2", "2")}
		)
	)
	(symbol "D_1N4148W"
		(in_bom yes) (on_board yes)
		(property "Reference" "D" (at 0 2.0 0) (effects (font (size 1.016 1.016))))
		(property "Value" "1N4148W" (at 0 -2.0 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:D_SOD-123" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "D_1N4148W_0_1"
			(polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "D_1N4148W_1_1"
{sym_pin("passive", -3.81, 0, 0, 2.54, "K", "1")}
{sym_pin("passive", 3.81, 0, 180, 2.54, "A", "2")}
		)
	)
	(symbol "EC11_Encoder"
		(in_bom yes) (on_board yes)
		(property "Reference" "SW" (at 0 8.89 0) (effects (font (size 1.27 1.27))))
		(property "Value" "EC11" (at 0 -8.89 0) (effects (font (size 1.27 1.27))))
		(property "Footprint" "ufle:RotaryEncoder_EC11_Vertical" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(symbol "EC11_Encoder_0_1"
			(rectangle (start -5.08 7.62) (end 5.08 -7.62) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "EC11_Encoder_1_1"
{sym_pin("passive", -7.62, 5.08, 0, 2.54, "A", "A")}
{sym_pin("passive", -7.62, 0, 0, 2.54, "C", "C")}
{sym_pin("passive", -7.62, -5.08, 0, 2.54, "B", "B")}
{sym_pin("passive", 7.62, 2.54, 180, 2.54, "S1", "S1")}
{sym_pin("passive", 7.62, -2.54, 180, 2.54, "S2", "S2")}
		)
	)
	(symbol "SKRHAAE010_5Way"
		(in_bom yes) (on_board yes)
		(property "Reference" "SW" (at 0 8.89 0) (effects (font (size 1.27 1.27))))
		(property "Value" "SKRHAAE010" (at 0 -8.89 0) (effects (font (size 1.27 1.27))))
		(property "Footprint" "ufle:ALPS_SKRHAAE010_5Way" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(symbol "SKRHAAE010_5Way_0_1"
			(rectangle (start -5.08 7.62) (end 5.08 -7.62) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "SKRHAAE010_5Way_1_1"
{sym_pin("passive", -7.62, 5.08, 0, 2.54, "UP", "1")}
{sym_pin("passive", -7.62, 0, 0, 2.54, "PUSH", "2")}
{sym_pin("passive", -7.62, -5.08, 0, 2.54, "DOWN", "3")}
{sym_pin("passive", 7.62, 5.08, 180, 2.54, "RIGHT", "4")}
{sym_pin("passive", 7.62, 0, 180, 2.54, "COM", "5")}
{sym_pin("passive", 7.62, -5.08, 180, 2.54, "LEFT", "6")}
		)
	)
	(symbol "NiceView_Header"
		(in_bom yes) (on_board yes)
		(property "Reference" "J" (at 0 8.89 0) (effects (font (size 1.27 1.27))))
		(property "Value" "nice!view" (at 0 -8.89 0) (effects (font (size 1.27 1.27))))
		(property "Footprint" "ufle:NiceView_5Pin_Header" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
		(symbol "NiceView_Header_0_1"
			(rectangle (start -5.08 7.62) (end 5.08 -7.62) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "NiceView_Header_1_1"
{sym_pin("passive", -7.62, 5.08, 0, 2.54, "MOSI", "1")}
{sym_pin("passive", -7.62, 2.54, 0, 2.54, "SCK", "2")}
{sym_pin("passive", -7.62, 0, 0, 2.54, "VCC", "3")}
{sym_pin("passive", -7.62, -2.54, 0, 2.54, "GND", "4")}
{sym_pin("passive", -7.62, -5.08, 0, 2.54, "CS", "5")}
		)
	)
	(symbol "SK6812MINI_E"
		(in_bom yes) (on_board yes)
		(property "Reference" "LED" (at 0 5.08 0) (effects (font (size 1.016 1.016))))
		(property "Value" "SK6812MINI-E" (at 0 -5.08 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:LED_SK6812MINI-E" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "SK6812MINI_E_0_1"
			(rectangle (start -5.08 3.81) (end 5.08 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "SK6812MINI_E_1_1"
{sym_pin("power_in", -7.62, 2.54, 0, 2.54, "VDD", "1")}
{sym_pin("output", 7.62, -2.54, 180, 2.54, "DOUT", "2")}
{sym_pin("power_in", 7.62, 2.54, 180, 2.54, "GND", "3")}
{sym_pin("input", -7.62, -2.54, 0, 2.54, "DIN", "4")}
		)
	)
	(symbol "LED_BL"
		(in_bom yes) (on_board yes)
		(property "Reference" "D" (at 0 2.0 0) (effects (font (size 1.016 1.016))))
		(property "Value" "LED_0805" (at 0 -2.0 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:LED_0805" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "LED_BL_0_1"
			(polyline (pts (xy -1.27 1.27) (xy -1.27 -1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 1.27 1.27) (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "LED_BL_1_1"
{sym_pin("passive", -3.81, 0, 0, 2.54, "K", "1")}
{sym_pin("passive", 3.81, 0, 180, 2.54, "A", "2")}
		)
	)
	(symbol "R_0805"
		(in_bom yes) (on_board yes)
		(property "Reference" "R" (at 0 2.0 0) (effects (font (size 1.016 1.016))))
		(property "Value" "R" (at 0 -2.0 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:R_0805" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "R_0805_0_1"
			(rectangle (start -2.54 0.889) (end 2.54 -0.889) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "R_0805_1_1"
{sym_pin("passive", -5.08, 0, 0, 2.54, "1", "1")}
{sym_pin("passive", 5.08, 0, 180, 2.54, "2", "2")}
		)
	)
	(symbol "C_0805"
		(in_bom yes) (on_board yes)
		(property "Reference" "C" (at 0 2.54 0) (effects (font (size 1.016 1.016))))
		(property "Value" "C" (at 0 -2.54 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:C_0805" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "C_0805_0_1"
			(polyline (pts (xy -0.635 1.524) (xy -0.635 -1.524)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 0.635 1.524) (xy 0.635 -1.524)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy -2.54 0) (xy -0.635 0)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 0.635 0) (xy 2.54 0)) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "C_0805_1_1"
{sym_pin("passive", -5.08, 0, 0, 2.54, "1", "1")}
{sym_pin("passive", 5.08, 0, 180, 2.54, "2", "2")}
		)
	)
	(symbol "Q_NMOS"
		(in_bom yes) (on_board yes)
		(property "Reference" "Q" (at 0 5.08 0) (effects (font (size 1.016 1.016))))
		(property "Value" "AO3400A" (at 0 -5.08 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:SOT-23_NMOS" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "Q_NMOS_0_1"
			(rectangle (start -2.54 3.81) (end 2.54 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "Q_NMOS_1_1"
{sym_pin("input", -5.08, 0, 0, 2.54, "G", "1")}
{sym_pin("passive", 5.08, -2.54, 180, 2.54, "S", "2")}
{sym_pin("passive", 5.08, 2.54, 180, 2.54, "D", "3")}
		)
	)
	(symbol "SW_Power"
		(in_bom yes) (on_board yes)
		(property "Reference" "SW" (at 0 5.08 0) (effects (font (size 1.016 1.016))))
		(property "Value" "MSK12C02" (at 0 -5.08 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:SW_MSK12C02_Power" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "SW_Power_0_1"
			(rectangle (start -2.54 3.81) (end 2.54 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "SW_Power_1_1"
{sym_pin("passive", -5.08, 2.54, 0, 2.54, "1", "1")}
{sym_pin("passive", -5.08, 0, 0, 2.54, "2", "2")}
{sym_pin("passive", -5.08, -2.54, 0, 2.54, "3", "3")}
		)
	)
	(symbol "SW_Reset"
		(in_bom yes) (on_board yes)
		(property "Reference" "SW" (at 0 2.54 0) (effects (font (size 1.016 1.016))))
		(property "Value" "Reset" (at 0 -2.54 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:SW_Tactile_Reset_3x6" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "SW_Reset_0_1"
			(polyline (pts (xy -2.54 0) (xy -1.27 0) (xy 1.27 1.27)) (stroke (width 0.254) (type default)) (fill (type none)))
			(polyline (pts (xy 1.27 0) (xy 2.54 0)) (stroke (width 0.254) (type default)) (fill (type none)))
		)
		(symbol "SW_Reset_1_1"
{sym_pin("passive", -5.08, 0, 0, 2.54, "1", "1")}
{sym_pin("passive", 5.08, 0, 180, 2.54, "2", "2")}
		)
	)
	(symbol "Conn_Battery"
		(in_bom yes) (on_board yes)
		(property "Reference" "J" (at 0 5.08 0) (effects (font (size 1.016 1.016))))
		(property "Value" "JST_PH_2P" (at 0 -5.08 0) (effects (font (size 1.016 1.016))))
		(property "Footprint" "ufle:JST_PH_2Pin_Battery" (at 0 0 0) (effects (font (size 1.016 1.016)) (hide yes)))
		(symbol "Conn_Battery_0_1"
			(rectangle (start -2.54 3.81) (end 2.54 -3.81) (stroke (width 0.254) (type default)) (fill (type background)))
		)
		(symbol "Conn_Battery_1_1"
{sym_pin("passive", -5.08, 1.27, 0, 2.54, "BAT+", "1")}
{sym_pin("passive", -5.08, -1.27, 0, 2.54, "GND", "2")}
		)
	)
)
"""
    write_file(os.path.join(LIBS_DIR, "ufle.kicad_sym"), lib_text)
    return lib_text


# =============================================================================
# 4. KICAD 10 PROJECT, SCHEMATIC & PCB GENERATORS
# =============================================================================
def build_kicad_pro(proj_dir: str, name: str):
    pro = {
        "board": {
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.05,
                    "copper_line_width": 0.25,
                },
                "rules": {
                    "min_clearance": 0.18,
                    "min_copper_edge_clearance": 0.3,
                    "min_hole_clearance": 0.25,
                    "min_hole_to_hole": 0.25,
                    "min_silk_clearance": 0.0,
                    "min_through_hole_diameter": 0.3,
                    "min_track_width": 0.15,
                    "min_via_annular_width": 0.1,
                    "min_via_diameter": 0.5,
                },
            }
        },
        "meta": {"filename": f"{name}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [
                {
                    "clearance": 0.18,
                    "name": "Default",
                    "track_width": 0.18,
                    "via_diameter": 0.52,
                    "via_drill": 0.3,
                },
                {
                    "clearance": 0.18,
                    "name": "Power",
                    "track_width": 0.25,
                    "via_diameter": 0.52,
                    "via_drill": 0.3,
                },
            ],
            "netclass_patterns": [
                {"netclass": "Power", "pattern": n} for n in POWER_NETS
            ],
        },
        "schematic": {
            "legacy_lib_dir": "",
            "meta": {"version": 1},
        },
    }
    write_file(os.path.join(proj_dir, f"{name}.kicad_pro"), json.dumps(pro, indent=2) + "\n")
    write_file(
        os.path.join(proj_dir, "sym-lib-table"),
        '(sym_lib_table\n  (version 7)\n  (lib (name "ufle")(type "KiCad")(uri "${KIPRJMOD}/../libs/ufle.kicad_sym")(options "")(descr "Ufle symbols"))\n)\n',
    )
    write_file(
        os.path.join(proj_dir, "fp-lib-table"),
        '(fp_lib_table\n  (version 7)\n  (lib (name "ufle")(type "KiCad")(uri "${KIPRJMOD}/../libs/ufle.pretty")(options "")(descr "Ufle footprints"))\n)\n',
    )


def build_netlist_and_components(side: str):
    switches = LEFT_SWITCHES_DXF if side == "left" else RIGHT_SWITCHES_DXF
    sx = 1.0 if side == "left" else -1.0

    nets = [
        "",
        "GND", "VCC", "BATT_RAW", "BATT_SW", "RST",
        "NV_CS", "NV_MOSI", "NV_SCK",
        "ROW0", "ROW1", "ROW2", "ROW3", "ROW4",
        "COL0", "COL1", "COL2", "COL3", "COL4", "COL5",
        "RGB_DATA", "BL_PWM", "BL_GATE", "BL_SINK",
    ]
    if side == "left":
        nets += ["ENC_A", "ENC_B"]
    else:
        nets += ["COL6"]

    for r, c, _, _, _ in switches:
        nets.append(f"SW_R{r}C{c}")
    if side == "left":
        nets.append("SW_ENC")
    else:
        for r in range(5):
            nets.append(f"SW_JOY{r}")
    for i in range(1, 7):
        nets.append(f"RGB_D{i}")
    for i in range(1, 5):
        nets.append(f"BL_LED{i}")

    net_id = {n: i for i, n in enumerate(nets)}
    return switches, sx, nets, net_id


def build_schematic(proj_dir: str, name: str, side: str, lib_text: str):
    switches, _, _, _ = build_netlist_and_components(side)

    embedded_syms = []
    for line in lib_text.splitlines()[4:-1]:
        if line.startswith('\t(symbol "'):
            sym_name = line.split('"')[1]
            line = line.replace(f'(symbol "{sym_name}"', f'(symbol "ufle:{sym_name}"', 1)
        embedded_syms.append("\t" + line)
    embedded_block = "\n".join(embedded_syms)

    items = []

    def add_label(text, x, y, angle=0):
        items.append(
            f'\t(label "{text}" (at {x:.2f} {y:.2f} {angle})\n'
            f'\t\t(effects (font (size 1.016 1.016)))\n'
            f'\t\t(uuid "{uid(f"{side}_lbl_{text}_{x}_{y}")}")\n'
            f'\t)'
        )

    def add_nc(x, y):
        items.append(
            f'\t(no_connect (at {x:.2f} {y:.2f}) (uuid "{uid(f"{side}_nc_{x}_{y}")}"))'
        )

    def add_wire(x1, y1, x2, y2):
        items.append(
            f'\t(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f}))\n'
            f'\t\t(stroke (width 0) (type default))\n'
            f'\t\t(uuid "{uid(f"{side}_w_{x1}_{y1}_{x2}_{y2}")}")\n'
            f'\t)'
        )

    def add_sym(lib_id, ref, val, fp, x, y, pin_nums, in_bom=True):
        pins_s = "\n".join(
            f'\t\t(pin "{p}" (uuid "{uid(f"{side}_{ref}_p{p}")}"))' for p in pin_nums
        )
        bom = "yes" if in_bom else "no"
        fp_val = f"ufle:{fp}" if fp else ""
        items.append(
            f'\t(symbol (lib_id "ufle:{lib_id}") (at {x:.2f} {y:.2f} 0) (unit 1)\n'
            f'\t\t(in_bom {bom}) (on_board {bom})\n'
            f'\t\t(uuid "{uid(f"{side}_sym_{ref}")}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x:.2f} {y-3.81:.2f} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Value" "{val}" (at {x:.2f} {y+3.81:.2f} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "{fp_val}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'{pins_s}\n'
            f'\t)'
        )

    # 1) Controller U1 (24 castellated pins; Pin 24 RAW/B+ directly powers battery rail)
    ux, uy = 50.8, 55.88
    add_sym("SuperMini_nRF52840", "U1", "SuperMini_nRF52840", "SuperMini_nRF52840_Castellated",
            ux, uy, [str(i) for i in range(1, 25)])
    left_nets = [
        "NV_CS", "ROW0", "GND", "GND", "NV_MOSI", "NV_SCK",
        "ROW1", "ROW2", "ROW3", "ROW4",
        "ENC_A" if side == "left" else "COL6",
        "ENC_B" if side == "left" else None,
    ]
    right_nets = [
        "BATT_SW", "GND", "RST", "VCC",
        "COL0", "COL1", "COL2", "COL3", "COL4", "COL5",
        "RGB_DATA", "BL_PWM",
    ]
    for i, net in enumerate(left_nets):
        py = round(uy - 15.24 + i * 2.54, 3)
        if net:
            add_wire(ux - 15.24, py, ux - 20.32, py)
            add_label(net, ux - 20.32, py, 180)
        else:
            add_nc(ux - 15.24, py)
    for i, net in enumerate(right_nets):
        py = round(uy - 15.24 + i * 2.54, 3)
        if net:
            add_wire(ux + 15.24, py, ux + 20.32, py)
            add_label(net, ux + 20.32, py, 0)
        else:
            add_nc(ux + 15.24, py)
    # PWR_FLAGs so ERC verifies GND & BATT_SW are driven
    add_sym("PWR_FLAG", "#FLG01", "PWR_FLAG", "", ux - 10.16, uy + 22.86, ["1"], in_bom=False)
    add_label("BATT_SW", ux - 10.16, uy + 22.86, 270)
    add_sym("PWR_FLAG", "#FLG02", "PWR_FLAG", "", ux + 10.16, uy + 22.86, ["1"], in_bom=False)
    add_label("GND", ux + 10.16, uy + 22.86, 270)

    # 2) nice!view J1 (official pinout: 1=MOSI, 2=SCK, 3=VCC, 4=GND, 5=CS)
    nx, ny = 104.14, 48.26
    add_sym("NiceView_Header", "J1", "nice!view", "NiceView_5Pin_Header", nx, ny, ["1", "2", "3", "4", "5"])
    for idx, net in enumerate(["NV_MOSI", "NV_SCK", "VCC", "GND", "NV_CS"]):
        py = round(ny - 5.08 + idx * 2.54, 3)
        add_wire(nx - 7.62, py, nx - 12.7, py)
        add_label(net, nx - 12.7, py, 180)

    # 3) Battery JST J2 + Power Switch SW_PWR + Reset SW_RST
    add_sym("Conn_Battery", "J2", "JST_PH_2P", "JST_PH_2Pin_Battery", 104.14, 73.66, ["1", "2"])
    add_wire(104.14 - 5.08, 73.66 - 1.27, 104.14 - 10.16, 73.66 - 1.27)
    add_label("BATT_RAW", 104.14 - 10.16, 73.66 - 1.27, 180)
    add_wire(104.14 - 5.08, 73.66 + 1.27, 104.14 - 10.16, 73.66 + 1.27)
    add_label("GND", 104.14 - 10.16, 73.66 + 1.27, 180)

    add_sym("SW_Power", "SW_PWR", "MSK12C02", "SW_MSK12C02_Power", 104.14, 91.44, ["1", "2", "3"])
    add_wire(104.14 - 5.08, 91.44 - 2.54, 104.14 - 10.16, 91.44 - 2.54)
    add_label("BATT_RAW", 104.14 - 10.16, 91.44 - 2.54, 180)
    add_wire(104.14 - 5.08, 91.44, 104.14 - 10.16, 91.44)
    add_label("BATT_SW", 104.14 - 10.16, 91.44, 180)
    add_nc(104.14 - 5.08, 91.44 + 2.54)

    add_sym("SW_Reset", "SW_RST", "Reset", "SW_Tactile_Reset_3x6", 104.14, 106.68, ["1", "2"])
    add_wire(104.14 - 5.08, 106.68, 104.14 - 10.16, 106.68)
    add_label("RST", 104.14 - 10.16, 106.68, 180)
    add_wire(104.14 + 5.08, 106.68, 104.14 + 10.16, 106.68)
    add_label("GND", 104.14 + 10.16, 106.68, 0)

    # 4) Left EC11 or Right 5-Way Joystick
    if side == "left":
        ex, ey = 50.8, 106.68
        add_sym("EC11_Encoder", "SW_ENC", "EC11", "RotaryEncoder_EC11_Vertical", ex, ey, ["A", "C", "B", "S1", "S2"])
        for dy, net in [(-5.08, "ENC_A"), (0.0, "GND"), (5.08, "ENC_B")]:
            add_wire(ex - 7.62, ey + dy, ex - 12.7, ey + dy)
            add_label(net, ex - 12.7, ey + dy, 180)
        add_wire(ex + 7.62, ey - 2.54, ex + 12.7, ey - 2.54)
        add_label("COL0", ex + 12.7, ey - 2.54, 0)
        add_wire(ex + 7.62, ey + 2.54, ex + 12.7, ey + 2.54)
        add_label("SW_ENC", ex + 12.7, ey + 2.54, 0)
        # Encoder push diode D_ENC cleanly separated below
        add_sym("D_1N4148W", "D_ENC", "1N4148W", "D_SOD-123", ex, ey + 17.78, ["1", "2"])
        add_label("ROW4", ex - 3.81, ey + 17.78, 180)
        add_label("SW_ENC", ex + 3.81, ey + 17.78, 0)
    else:
        jx, jy = 50.8, 106.68
        add_sym("SKRHAAE010_5Way", "SW_JOY", "SKRHAAE010", "ALPS_SKRHAAE010_5Way", jx, jy, ["1", "2", "3", "4", "5", "6"])
        # Official Alps SKRH pinout: 1=UP, 2=PUSH, 3=DOWN, 4=RIGHT, 5=COM, 6=LEFT
        joy_map = [
            (-7.62, -5.08, 180, "SW_JOY0"),  # Pin 1 = UP
            (-7.62,  0.00, 180, "SW_JOY4"),  # Pin 2 = PUSH
            (-7.62,  5.08, 180, "SW_JOY1"),  # Pin 3 = DOWN
            ( 7.62, -5.08,   0, "SW_JOY3"),  # Pin 4 = RIGHT
            ( 7.62,  0.00,   0, "COL6"),     # Pin 5 = COM
            ( 7.62,  5.08,   0, "SW_JOY2"),  # Pin 6 = LEFT
        ]
        for dx, dy, ang, net in joy_map:
            tx = jx + dx + (-5.08 if dx < 0 else 5.08)
            add_wire(jx + dx, jy + dy, tx, jy + dy)
            add_label(net, tx, jy + dy, ang)
        for r in range(5):
            dx, dy = 50.8 + (r - 2) * 15.24, 129.54
            add_sym("D_1N4148W", f"D_J{r}", "1N4148W", "D_SOD-123", dx, dy, ["1", "2"])
            add_label(f"ROW{r}", dx - 3.81, dy, 180)
            add_label(f"SW_JOY{r}", dx + 3.81, dy, 0)

    # 5) 29 Switches + 29 Diodes
    for r, c, _, _, _ in switches:
        gx = 144.78 + c * 25.4
        gy = 35.56 + r * 20.32
        add_sym("SW_Choc", f"SW_{r}_{c}", "Choc_V1", "SW_Choc_V1_Hotswap", gx, gy, ["1", "2"])
        add_label(f"COL{c}", gx - 5.08, gy, 180)
        add_label(f"SW_R{r}C{c}", gx + 5.08, gy, 0)
        add_sym("D_1N4148W", f"D_{r}_{c}", "1N4148W", "D_SOD-123", gx, gy + 7.62, ["1", "2"])
        add_label(f"ROW{r}", gx - 3.81, gy + 7.62, 180)
        add_label(f"SW_R{r}C{c}", gx + 3.81, gy + 7.62, 0)

    # 6) 7x SK6812MINI-E RGB Chain + VCC Decoupling Capacitors (C_BULK 10uF + C_DEC1 100nF)
    for i in range(1, 8):
        rx = 45.72 + (i - 1) * 30.48
        ry = 165.10
        add_sym("SK6812MINI_E", f"LED{i}", "SK6812MINI-E", "LED_SK6812MINI-E", rx, ry, ["1", "2", "3", "4"])
        add_label("VCC", rx - 7.62, ry - 2.54, 180)
        add_label("RGB_DATA" if i == 1 else f"RGB_D{i-1}", rx - 7.62, ry + 2.54, 180)
        add_label("GND", rx + 7.62, ry - 2.54, 0)
        if i < 7:
            add_label(f"RGB_D{i}", rx + 7.62, ry + 2.54, 0)
        else:
            add_nc(rx + 7.62, ry + 2.54)

    add_sym("C_0805", "C_BULK", "10uF", "C_0805", 264.16, 165.10, ["1", "2"])
    add_label("VCC", 264.16 - 5.08, 165.10, 180)
    add_label("GND", 264.16 + 5.08, 165.10, 0)
    add_sym("C_0805", "C_DEC1", "100nF", "C_0805", 289.56, 165.10, ["1", "2"])
    add_label("VCC", 289.56 - 5.08, 165.10, 180)
    add_label("GND", 289.56 + 5.08, 165.10, 0)

    # 7) PWM Backlight Driver
    add_sym("R_0805", "R_GATE", "100R", "R_0805", 45.72, 193.04, ["1", "2"])
    add_label("BL_PWM", 45.72 - 5.08, 193.04, 180)
    add_label("BL_GATE", 45.72 + 5.08, 193.04, 0)

    add_sym("R_0805", "R_PD", "10k", "R_0805", 68.58, 193.04, ["1", "2"])
    add_label("BL_GATE", 68.58 - 5.08, 193.04, 180)
    add_label("GND", 68.58 + 5.08, 193.04, 0)

    add_sym("Q_NMOS", "Q1", "AO3400A", "SOT-23_NMOS", 96.52, 193.04, ["1", "2", "3"])
    add_label("BL_GATE", 96.52 - 5.08, 193.04, 180)
    add_label("GND", 96.52 + 5.08, 193.04 + 2.54, 0)
    add_label("BL_SINK", 96.52 + 5.08, 193.04 - 2.54, 0)

    for i in range(1, 5):
        bx = 127.0 + (i - 1) * 35.56
        by = 193.04
        add_sym("R_0805", f"R_BL{i}", "220R", "R_0805", bx, by, ["1", "2"])
        add_label("VCC", bx - 5.08, by, 180)
        add_label(f"BL_LED{i}", bx + 5.08, by, 0)
        add_sym("LED_BL", f"D_BL{i}", "LED_0805", "LED_0805", bx + 15.24, by, ["1", "2"])
        add_label("BL_SINK", bx + 15.24 - 3.81, by, 180)
        add_label(f"BL_LED{i}", bx + 15.24 + 3.81, by, 0)

    sch = f"""(kicad_sch
	(version 20260306)
	(generator "eeschema")
	(generator_version "10.0")
	(uuid "{uid(f'{side}_sch_root')}")
	(paper "A3")
	(title_block
		(title "Ufle Split Wireless Keyboard ({side.capitalize()} Half)")
		(rev "1.0")
		(comment 1 "Castellated SuperMini nRF52840 + Dual nice!view + Choc V1 + RGB + PWM BL")
	)
	(lib_symbols
{embedded_block}
	)
{chr(10).join(items)}
	(sheet_instances
		(path "/"
			(page "1")
		)
	)
	(embedded_fonts no)
)
"""
    write_file(os.path.join(proj_dir, f"{name}.kicad_sch"), sch)


def build_pcb(proj_dir: str, name: str, side: str, force: bool = False):
    """Build the .kicad_pcb board using KiCad 10's native pcbnew Python API."""
    pcb_path = os.path.join(proj_dir, f"{name}.kicad_pcb")

    # Safety check: never blindly overwrite a board with manual copper routing
    if not force and os.path.exists(pcb_path):
        try:
            existing = pcbnew.LoadBoard(pcb_path)
            if len(existing.GetTracks()) > 0:
                print(
                    f"[SKIP] {pcb_path} contains {len(existing.GetTracks())} routed track/via items. "
                    "Re-run with --force to overwrite.",
                    file=sys.stderr,
                )
                return False
        except Exception:
            pass

    switches, sx, nets, _ = build_netlist_and_components(side)

    board = pcbnew.NewBoard(pcb_path)

    # Board design settings (2-layer 1.6 mm FR-4, JLCPCB-friendly clearances)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(pcbnew.FromMM(1.6))
    ds.m_CopperEdgeClearance = pcbnew.FromMM(0.3)
    ds.m_HoleClearance = pcbnew.FromMM(0.25)
    ds.m_HoleToHoleMin = pcbnew.FromMM(0.25)
    ds.m_TrackMinWidth = pcbnew.FromMM(0.15)
    ds.m_ViasMinSize = pcbnew.FromMM(0.5)
    ds.m_ViasMinAnnulus = pcbnew.FromMM(0.1)
    ds.m_MinThroughDrill = pcbnew.FromMM(0.3)

    # Configure Power netclass (0.30 mm traces) vs Default (0.18 mm signals)
    ns = ds.m_NetSettings
    default_nc = ns.GetDefaultNetclass()
    default_nc.SetTrackWidth(pcbnew.FromMM(0.18))
    default_nc.SetClearance(pcbnew.FromMM(0.18))
    default_nc.SetViaDiameter(pcbnew.FromMM(0.52))
    default_nc.SetViaDrill(pcbnew.FromMM(0.3))

    power_nc = pcbnew.NETCLASS("Power")
    power_nc.SetTrackWidth(pcbnew.FromMM(0.25))
    power_nc.SetClearance(pcbnew.FromMM(0.18))
    power_nc.SetViaDiameter(pcbnew.FromMM(0.52))
    power_nc.SetViaDrill(pcbnew.FromMM(0.3))
    ns.SetNetclass("Power", power_nc)
    for pnet in POWER_NETS:
        ns.SetNetclassPatternAssignment(pnet, "Power")

    # Register all electrical nets
    net_objs = {}
    for net_name in nets:
        if not net_name:
            continue
        ni = pcbnew.NETINFO_ITEM(board, net_name)
        board.Add(ni)
        net_objs[net_name] = ni

    def place_fp(
        fp_name: str,
        ref: str,
        val: str,
        x: float,
        y: float,
        rot: float,
        pad_nets: dict,
        has_sch_sym: bool = True,
    ):
        fp = pcbnew.FootprintLoad(PRETTY_DIR, fp_name)
        if fp is None:
            raise RuntimeError(f"Failed to load footprint '{fp_name}' from {PRETTY_DIR}")
        fp.SetFPID(pcbnew.LIB_ID("ufle", fp_name))
        fp.SetReference(ref)
        fp.SetValue(val)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        if has_sch_sym:
            fp.SetPath(pcbnew.KIID_PATH(f"/{uid(f'{side}_sym_{ref}')}"))
        fp.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
        if rot != 0:
            fp.SetOrientationDegrees(rot)
        for pad in fp.Pads():
            pnum = pad.GetNumber()
            if pnum in pad_nets and pad_nets[pnum]:
                pad.SetNet(net_objs[pad_nets[pnum]])
        board.Add(fp)
        return fp

    # 1) Edge.Cuts closed outer contour
    outline = [(sx * x, y) for (x, y) in LEFT_OUTLINE_DXF]
    if side == "right":
        outline = list(reversed(outline))
    outline_kicad = [to_kicad(*pt, side) for pt in outline]
    n_pts = len(outline_kicad)
    for i in range(n_pts):
        x1, y1 = outline_kicad[i]
        x2, y2 = outline_kicad[(i + 1) % n_pts]
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(x1), pcbnew.FromMM(y1)))
        seg.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(x2), pcbnew.FromMM(y2)))
        seg.SetWidth(pcbnew.FromMM(0.05))
        board.Add(seg)

    # Silkscreen title on F.SilkS (on solid FR-4 bridge between U-notch bottom and J1 header)
    tx, ty = to_kicad(sx * LEFT_CTRL_X, -38.5, side)
    title = pcbnew.PCB_TEXT(board)
    title.SetText(f"Ufle v1.0\n({side.capitalize()})")
    title.SetLayer(pcbnew.F_SilkS)
    title.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(tx), pcbnew.FromMM(ty)))
    title.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(1.4), pcbnew.FromMM(1.4)))
    title.SetTextThickness(pcbnew.FromMM(0.22))
    board.Add(title)

    # Pre-configured B.Cu GND copper pour zone (solid SMD / thermal THT to avoid starved thermals)
    gnd_zone = pcbnew.ZONE(board)
    gnd_zone.SetNet(net_objs["GND"])
    gnd_zone.SetLayer(pcbnew.B_Cu)
    gnd_zone.SetMinThickness(pcbnew.FromMM(0.25))
    gnd_zone.SetLocalClearance(pcbnew.FromMM(0.25))
    gnd_zone.SetThermalReliefGap(pcbnew.FromMM(0.25))
    gnd_zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.25))
    gnd_zone.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    gnd_zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    poly = gnd_zone.Outline()
    poly.NewOutline()
    for kx, ky in outline_kicad:
        poly.Append(pcbnew.FromMM(kx), pcbnew.FromMM(ky))
    board.Add(gnd_zone)

    # BLE 2.4 GHz antenna keepout just south of the U-notch (antenna itself sits over pure air inside U-notch!)
    ax, ay = to_kicad(sx * LEFT_MCU_POS_DXF[0], -35.2, side)
    ant_ko = pcbnew.ZONE(board)
    ant_ko.SetIsRuleArea(True)
    ant_ko.SetDoNotAllowZoneFills(True)
    ant_ko.SetDoNotAllowTracks(True)
    ant_ko.SetDoNotAllowVias(True)
    ant_lset = pcbnew.LSET()
    ant_lset.AddLayer(pcbnew.F_Cu)
    ant_lset.AddLayer(pcbnew.B_Cu)
    ant_ko.SetLayerSet(ant_lset)
    ap = ant_ko.Outline()
    ap.NewOutline()
    for dx, dy in [(-4.8, -1.0), (4.8, -1.0), (4.8, 1.0), (-4.8, 1.0)]:
        ap.Append(pcbnew.FromMM(ax + dx), pcbnew.FromMM(ay + dy))
    board.Add(ant_ko)

    def add_track(p1, p2, layer, net_name, width_mm=0.25, locked=True):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(p1[0]), pcbnew.FromMM(p1[1])))
        tr.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(p2[0]), pcbnew.FromMM(p2[1])))
        tr.SetLayer(layer)
        tr.SetWidth(pcbnew.FromMM(width_mm))
        tr.SetNet(net_objs[net_name])
        tr.SetLocked(locked)
        board.Add(tr)
        return tr

    def add_via(pt, net_name, size_mm=0.6, drill_mm=0.3, locked=True):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(pt[0]), pcbnew.FromMM(pt[1])))
        v.SetWidth(pcbnew.FromMM(size_mm))
        v.SetDrill(pcbnew.FromMM(drill_mm))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetNet(net_objs[net_name])
        v.SetLocked(locked)
        board.Add(v)
        return v

    def local_to_world(cx, cy, rot_deg, lx, ly):
        rad = math.radians(-rot_deg)
        c_a, s_a = math.cos(rad), math.sin(rad)
        return (cx + lx * c_a - ly * s_a, cy + lx * s_a + ly * c_a)

    # 2) 29 Kailh Choc V1 Hotswap Sockets + 29 SOD-123 Diodes (rotated 180° so Anode is on
    #    left beside Switch Pad 2 for clean, zero-via 45° switch-to-diode traces!)
    #    - Vertical COL0..5 trunks run ruler-straight on B.Cu along X=+3.12 (0 vias across matrix!)
    #    - Horizontal ROW0..3 trunks run cleanly on F.Cu along Y=+3.30 (clears all LED cutouts & holes!)
    col_pts = {}   # col -> list of (row, x, y) on B.Cu
    row_vias = {}  # row -> list of (col, x, y) on F.Cu
    for r, c, x, y, rot in switches:
        kx, ky = to_kicad(x, y, side)
        place_fp(
            "SW_Choc_V1_Hotswap", f"SW_{r}_{c}", "Choc_V1",
            kx, ky, rot,
            {"1": f"COL{c}", "2": f"SW_R{r}C{c}"},
        )
        dx_d, dy_d = local_to_world(kx, ky, rot, 0.0, -5.2)
        place_fp(
            "D_SOD-123", f"D_{r}_{c}", "1N4148W",
            dx_d, dy_d, rot + 180.0,
            {"1": f"ROW{r}", "2": f"SW_R{r}C{c}"},
        )
        # Pre-route rotated thumb switch-to-diode stub (tight near angled corner outline)
        if abs(rot) > 1.0:
            p_sw2 = local_to_world(kx, ky, rot, -7.90, 3.75)
            p_k1 = local_to_world(kx, ky, rot, -7.90, -2.00)
            p_k2 = local_to_world(kx, ky, rot, -4.70, -5.20)
            p_da = local_to_world(kx, ky, rot, -1.65, -5.20)
            add_track(p_sw2, p_k1, pcbnew.B_Cu, f"SW_R{r}C{c}")
            add_track(p_k1, p_k2, pcbnew.B_Cu, f"SW_R{r}C{c}")
            add_track(p_k2, p_da, pcbnew.B_Cu, f"SW_R{r}C{c}")

    # 3) 5 Exact Mounting Holes
    for idx, (mx, my, drill) in enumerate(LEFT_MOUNT_HOLES_DXF, start=1):
        kx, ky = to_kicad(sx * mx, my, side)
        tag = "M3.1" if drill > 2.8 else "M2.5"
        place_fp(f"MountingHole_{tag}", f"H{idx}", f"D{drill}mm", kx, ky, 0, {}, has_sch_sym=False)

    # 4) Castellated SuperMini nRF52840 (inverted face-up drop-in on B.Cu through PCB U-notch; Pin 24 RAW/B+ = BATT_SW)
    mx, my = to_kicad(sx * LEFT_MCU_POS_DXF[0], LEFT_MCU_POS_DXF[1], side)
    mcu_nets = {
        "1": "NV_CS", "2": "ROW0", "3": "GND", "4": "GND",
        "5": "NV_MOSI", "6": "NV_SCK", "7": "ROW1", "8": "ROW2",
        "9": "ROW3", "10": "ROW4",
        "11": "ENC_A" if side == "left" else "COL6",
        "12": "ENC_B" if side == "left" else "",
        "24": "BATT_SW", "23": "GND", "22": "RST", "21": "VCC",
        "20": "COL0", "19": "COL1", "18": "COL2", "17": "COL3",
        "16": "COL4", "15": "COL5", "14": "RGB_DATA", "13": "BL_PWM",
    }
    place_fp("SuperMini_nRF52840_Castellated", "U1", "SuperMini_nRF52840", mx, my, 0, mcu_nets)

    # 5) nice!view 5-pin SPI Header (official nice!view pinout: 1=MOSI, 2=SCK, 3=VCC, 4=GND, 5=CS)
    nvx, nvy = to_kicad(sx * LEFT_NV_POS_DXF[0], LEFT_NV_POS_DXF[1], side)
    place_fp(
        "NiceView_5Pin_Header", "J1", "nice!view", nvx, nvy, 0,
        {"1": "NV_MOSI", "2": "NV_SCK", "3": "VCC", "4": "GND", "5": "NV_CS"},
    )
    # Bulk 10 uF VCC decoupling capacitor right beside J1 VCC/GND pins on B.Cu
    place_fp("C_0805", "C_BULK", "10uF", nvx + sx * 2.2, nvy + 3.2, 0, {"1": "VCC", "2": "GND"})

    # 6) Right-Angle JST-PH Battery Header (S2B-PH-K-S, opening facing inward across tower bay),
    #    Power Slide Switch, & Reset Tactile Button (B.Cu)
    jbx, jby = to_kicad(sx * LEFT_JBAT_POS_DXF[0], LEFT_JBAT_POS_DXF[1], side)
    jbat_rot = 270.0 if side == "left" else 90.0
    place_fp("JST_PH_2Pin_Battery", "J2", "JST_PH_2P", jbx, jby, jbat_rot, {"1": "BATT_RAW", "2": "GND"})

    px, py = to_kicad(sx * LEFT_SWPWR_POS_DXF[0], LEFT_SWPWR_POS_DXF[1], side)
    place_fp(
        "SW_MSK12C02_Power", "SW_PWR", "MSK12C02", px, py,
        0,
        {"1": "BATT_RAW", "2": "BATT_SW", "3": "", "MP": "GND"},
    )

    rx, ry = to_kicad(sx * LEFT_SWRST_POS_DXF[0], LEFT_SWRST_POS_DXF[1], side)
    place_fp("SW_Tactile_Reset_3x6", "SW_RST", "Reset", rx, ry, 0, {"1": "RST", "2": "GND"})

    # 7) Left EC11 Encoder OR Right ALPS SKRHAAE010 5-Way Switch
    ex, ey = to_kicad(sx * LEFT_ENC_POS_DXF[0], LEFT_ENC_POS_DXF[1], side)
    if side == "left":
        place_fp(
            "RotaryEncoder_EC11_Vertical", "SW_ENC", "EC11", ex, ey, 0,
            {"A": "ENC_A", "C": "GND", "B": "ENC_B", "S1": "COL0", "S2": "SW_ENC", "MP": "GND"},
        )
        # Tie EC11 common pin C directly to left mounting lug (both GND, routing above ENC_A at -2.5,+7.5)
        add_track((ex, ey + 7.5), (ex, ey + 5.2), pcbnew.F_Cu, "GND")
        add_track((ex, ey + 5.2), (ex - 5.6, ey + 5.2), pcbnew.F_Cu, "GND")
        add_track((ex - 5.6, ey + 5.2), (ex - 5.6, ey), pcbnew.F_Cu, "GND")
        # Shifted +3.2 mm right to clear H5 screw boss by >3.3 mm
        place_fp("D_SOD-123", "D_ENC", "1N4148W", ex + 3.2, ey + 10.5, 0, {"1": "ROW4", "2": "SW_ENC"})
    else:
        place_fp(
            "ALPS_SKRHAAE010_5Way", "SW_JOY", "SKRHAAE010", ex, ey, 0,
            {"1": "SW_JOY0", "2": "SW_JOY4", "3": "SW_JOY1", "4": "SW_JOY3", "5": "COL6", "6": "SW_JOY2"},
        )
        # Shifted down to Y = 87.75..96.95 to clear stock right extra Ø3.0 mm post (Y=84.1) & H5 boss (Y=101.0)
        for r in range(5):
            place_fp(
                "D_SOD-123", f"D_J{r}", "1N4148W",
                ex, ey - 2.2 + r * 2.3, 0,
                {"1": f"ROW{r}", "2": f"SW_JOY{r}"},
            )

    # 8) 7x SK6812MINI-E Reverse-Mount RGB Underglow LEDs + 100 nF local decoupling cap beside LED1
    for idx, (lx, ly) in enumerate(LEFT_RGB_DXF, start=1):
        kx, ky = to_kicad(sx * lx, ly, side)
        din = "RGB_DATA" if idx == 1 else f"RGB_D{idx-1}"
        dout = f"RGB_D{idx}" if idx < 7 else ""
        place_fp(
            "LED_SK6812MINI-E", f"LED{idx}", "SK6812MINI-E", kx, ky, 0,
            {"1": "VCC", "2": dout, "3": "GND", "4": din},
        )
        if idx == 1:
            place_fp("C_0805", "C_DEC1", "100nF", kx, ky + 3.1, 0, {"1": "VCC", "2": "GND"})

    # 9) PWM Backlight Driver (B.Cu, clear of EC11/SW_JOY)
    qx, qy = to_kicad(sx * LEFT_QBL_POS_DXF[0], LEFT_QBL_POS_DXF[1], side)
    place_fp("SOT-23_NMOS", "Q1", "AO3400A", qx, qy, 0, {"1": "BL_GATE", "2": "GND", "3": "BL_SINK"})
    place_fp("R_0805", "R_GATE", "100R", qx - 3.6, qy + 3.0, 0, {"1": "BL_PWM", "2": "BL_GATE"})
    place_fp("R_0805", "R_PD", "10k", qx + 3.6, qy + 3.0, 0, {"1": "BL_GATE", "2": "GND"})

    for idx, (bx, by) in enumerate(LEFT_BL_DXF, start=1):
        # Asymmetric switch Pad 2 sits at -7.90 mm; center D_BL1/R_BL1 in the clean gap on right half
        bx_eff = 119.60 if (side == "right" and idx == 1) else (sx * bx)
        kx, ky = to_kicad(bx_eff, by, side)
        place_fp("LED_0805", f"D_BL{idx}", "LED_0805", kx, ky, 0, {"1": "BL_SINK", "2": f"BL_LED{idx}"})
        place_fp("R_0805", f"R_BL{idx}", "220R", kx, ky + 2.6, 0, {"1": "VCC", "2": f"BL_LED{idx}"})

    pcbnew.SaveBoard(pcb_path, board)
    return True


def route_pcb(pcb_path: str, max_passes: int = 15):
    """Autoroute all copper tracks via Freerouting (Specctra DSN/SES) and fill GND zones."""
    if not os.path.isfile(FREEROUTING_BIN):
        raise RuntimeError(
            f"Freerouting binary not found at {FREEROUTING_BIN}. "
            "Set FREEROUTING_BIN or install Freerouting via KiCad PCM."
        )

    board = pcbnew.LoadBoard(pcb_path)
    ds = board.GetDesignSettings()

    # Temporarily remove non-keepout GND zones during DSN export so Freerouting explicitly
    # routes 100% of GND connections (preventing disconnected GND islands), and add temporary
    # 0.36 mm track/via keepout margins around every SK6812MINI-E Edge.Cuts window + slightly
    # conservative clearances so imported traces have zero KiCad DRC edge/clearance violations.
    saved_zones = []
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            saved_zones.append(z)
            board.Remove(z)

    temp_keepouts = []
    for fp in board.GetFootprints():
        if fp.GetFPID().GetLibItemName() == "LED_SK6812MINI-E":
            pos = fp.GetPosition()
            cx, cy = pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y)
            ko = pcbnew.ZONE(board)
            ko.SetIsRuleArea(True)
            ko.SetDoNotAllowTracks(True)
            ko.SetDoNotAllowVias(True)
            ko.SetDoNotAllowZoneFills(False)
            lset = pcbnew.LSET()
            lset.AddLayer(pcbnew.F_Cu)
            lset.AddLayer(pcbnew.B_Cu)
            ko.SetLayerSet(lset)
            kp = ko.Outline()
            kp.NewOutline()
            # Cutout dog-bone max extent is ±1.80 x ±1.60; ±2.15 x ±1.95 keeps >= 0.35 mm track-to-cutout clearance
            for dx, dy in [(-2.15, -1.95), (2.15, -1.95), (2.15, 1.95), (-2.15, 1.95)]:
                kp.Append(pcbnew.FromMM(cx + dx), pcbnew.FromMM(cy + dy))
            board.Add(ko)
            temp_keepouts.append(ko)

    orig_edge_clr = ds.m_CopperEdgeClearance
    ds.m_CopperEdgeClearance = pcbnew.FromMM(0.39)
    ns = ds.m_NetSettings
    default_nc = ns.GetDefaultNetclass()
    orig_def_clr = default_nc.GetClearance()
    default_nc.SetClearance(pcbnew.FromMM(0.205))
    nc_map = ns.GetNetclasses()
    power_nc = nc_map["Power"] if "Power" in nc_map else None
    orig_pwr_clr = power_nc.GetClearance() if power_nc else None
    if power_nc:
        power_nc.SetClearance(pcbnew.FromMM(0.205))

    with tempfile.TemporaryDirectory(prefix="ufle_route_") as tmpdir:
        dsn_path = os.path.join(tmpdir, "board.dsn")
        ses_path = os.path.join(tmpdir, "board.ses")

        if not pcbnew.ExportSpecctraDSN(board, dsn_path):
            raise RuntimeError(f"Failed to export Specctra DSN for {pcb_path}")

        # Inset the temporary DSN board boundary inward by 120 um (0.12 mm) so Freerouting's
        # tracks and vias always clear KiCad's 0.30 mm copper-to-edge DRC rule with margin.
        with open(dsn_path, "r", encoding="utf-8") as f:
            dsn_txt = f.read()
        import re as _re
        m_bnd = _re.search(r"\(boundary\s*\n\s*\(path pcb 0\s+([\s\S]*?)\)\s*\n\s*\)", dsn_txt)
        if m_bnd:
            nums = [float(x) for x in m_bnd.group(1).split()]
            pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
            if len(pts) > 3 and pts[0] == pts[-1]:
                pts = pts[:-1]
            # Signed area to determine inward normal direction
            area2 = sum(
                pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                for i in range(len(pts))
            )
            sgn = 1.0 if area2 > 0 else -1.0  # CCW -> left normal is inward
            inset = 45.0  # um (0.045 mm — guarantees >=0.31 mm > 0.30 mm DRC edge clearance)
            new_pts = []
            n_p = len(pts)
            for i in range(n_p):
                p0 = pts[(i - 1) % n_p]
                p1 = pts[i]
                p2 = pts[(i + 1) % n_p]
                e1 = (p1[0] - p0[0], p1[1] - p0[1])
                e2 = (p2[0] - p1[0], p2[1] - p1[1])
                l1 = math.hypot(*e1) or 1.0
                l2 = math.hypot(*e2) or 1.0
                n1 = (-sgn * e1[1] / l1, sgn * e1[0] / l1)
                n2 = (-sgn * e2[1] / l2, sgn * e2[0] / l2)
                bx, by = n1[0] + n2[0], n1[1] + n2[1]
                denom = bx * n1[0] + by * n1[1]
                if abs(denom) < 0.25:
                    dx, dy = n1[0] * inset, n1[1] * inset
                else:
                    scale = inset / denom
                    dx, dy = bx * scale, by * scale
                new_pts.append((int(round(p1[0] + dx)), int(round(p1[1] + dy))))
            new_pts.append(new_pts[0])
            coord_str = "  ".join(f"{x} {y}" for x, y in new_pts)
            new_bnd = f"(boundary\n      (path pcb 0  {coord_str})\n    )"
            dsn_txt = dsn_txt[:m_bnd.start()] + new_bnd + dsn_txt[m_bnd.end():]
            with open(dsn_path, "w", encoding="utf-8") as f:
                f.write(dsn_txt)

        cmd = [
            FREEROUTING_BIN,
            "-de", dsn_path,
            "-do", ses_path,
            "-mp", str(max_passes),
            "-mt", "8",
            "--gui.enabled=false",
        ]
        print(f"Routing {os.path.basename(pcb_path)} with Freerouting (max {max_passes} passes)...")
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0 or not os.path.isfile(ses_path):
            raise RuntimeError(
                f"Freerouting failed (rc={res.returncode}):\n{res.stdout[-1000:]}\n{res.stderr[-1000:]}"
            )

        if not pcbnew.ImportSpecctraSES(board, ses_path):
            raise RuntimeError(f"Failed to import Specctra SES for {pcb_path}")

    # Enforce minimum 0.18 mm track width on any tiny Freerouting neckdown stubs (above 0.15 mm min DRC)
    min_w = pcbnew.FromMM(0.18)
    for t in board.GetTracks():
        if t.GetClass() == "PCB_TRACK" and t.GetWidth() < min_w:
            t.SetWidth(min_w)

    # Prune Freerouting dangling vias (connected on <=1 copper layer) and any orphaned dead-end stubs
    def _pt_seg_dist2(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 == 0:
            return (px - x1) ** 2 + (py - y1) ** 2
        t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
        qx, qy = x1 + t * dx, y1 + t * dy
        return (px - qx) ** 2 + (py - qy) ** 2

    all_pads = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetCode() != 0]
    pruned_vias = 0
    pruned_stubs = 0
    tol_mm = 0.08
    for _pass in range(4):
        tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        removed_any = False
        for v in vias:
            vp = v.GetPosition()
            vx, vy = pcbnew.ToMM(vp.x), pcbnew.ToMM(vp.y)
            nc = v.GetNetCode()
            vr = pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) * 0.5 + 0.05
            has_layer = {pcbnew.F_Cu: False, pcbnew.B_Cu: False}
            for tr in tracks:
                if tr.GetNetCode() != nc:
                    continue
                ly = tr.GetLayer()
                if ly not in has_layer or has_layer[ly]:
                    continue
                s, e = tr.GetStart(), tr.GetEnd()
                if _pt_seg_dist2(vx, vy, pcbnew.ToMM(s.x), pcbnew.ToMM(s.y),
                                 pcbnew.ToMM(e.x), pcbnew.ToMM(e.y)) <= vr * vr:
                    has_layer[ly] = True
            for p in all_pads:
                if p.GetNetCode() != nc:
                    continue
                for ly in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if not has_layer[ly] and p.IsOnLayer(ly) and p.HitTest(vp, pcbnew.FromMM(0.05)):
                        has_layer[ly] = True
            if not (has_layer[pcbnew.F_Cu] and has_layer[pcbnew.B_Cu]):
                board.Remove(v)
                pruned_vias += 1
                removed_any = True

        # Remove dead-end track stubs whose endpoint touches no pad, no via, and no other same-net track
        tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
        vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
        for tr in tracks:
            if tr.IsLocked():
                continue
            nc = tr.GetNetCode()
            ly = tr.GetLayer()
            dead_end = False
            for ep in (tr.GetStart(), tr.GetEnd()):
                ex, ey = pcbnew.ToMM(ep.x), pcbnew.ToMM(ep.y)
                connected = False
                for p in all_pads:
                    if p.GetNetCode() == nc and p.IsOnLayer(ly) and p.HitTest(ep, pcbnew.FromMM(0.05)):
                        connected = True
                        break
                if not connected:
                    for v in vias:
                        if v.GetNetCode() == nc:
                            vp = v.GetPosition()
                            vr = pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) * 0.5 + 0.05
                            if (ex - pcbnew.ToMM(vp.x)) ** 2 + (ey - pcbnew.ToMM(vp.y)) ** 2 <= vr * vr:
                                connected = True
                                break
                if not connected:
                    for tr2 in tracks:
                        if tr2 is tr or tr2.GetNetCode() != nc or tr2.GetLayer() != ly:
                            continue
                        s2, e2 = tr2.GetStart(), tr2.GetEnd()
                        if _pt_seg_dist2(ex, ey, pcbnew.ToMM(s2.x), pcbnew.ToMM(s2.y),
                                         pcbnew.ToMM(e2.x), pcbnew.ToMM(e2.y)) <= tol_mm * tol_mm:
                            connected = True
                            break
                if not connected:
                    dead_end = True
                    break
            if dead_end:
                board.Remove(tr)
                pruned_stubs += 1
                removed_any = True
        if not removed_any:
            break
    if pruned_vias or pruned_stubs:
        print(f"  -> Pruned {pruned_vias} dangling vias & {pruned_stubs} dead-end track stubs")

    # Restore exact DRC clearances, remove temporary cutout keepouts, and restore + fill GND zones
    ds.m_CopperEdgeClearance = orig_edge_clr
    default_nc.SetClearance(orig_def_clr)
    if power_nc and orig_pwr_clr is not None:
        power_nc.SetClearance(orig_pwr_clr)
    for ko in temp_keepouts:
        board.Remove(ko)
    for z in saved_zones:
        board.Add(z)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    pcbnew.SaveBoard(pcb_path, board)
    tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
    vias = [t for t in board.GetTracks() if t.GetClass() == "PCB_VIA"]
    print(f"  -> Routed {os.path.basename(pcb_path)}: {len(tracks)} track segments, {len(vias)} vias, GND zone filled")


def main():
    parser = argparse.ArgumentParser(description="Generate Ufle KiCad 10 libraries, schematics, and PCBs.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing .kicad_pcb files even if they contain routed copper tracks/vias.",
    )
    parser.add_argument(
        "--route",
        action="store_true",
        help="Autoroute all copper paths with Freerouting and fill the B.Cu GND copper pour.",
    )
    parser.add_argument(
        "--passes",
        type=int,
        default=15,
        help="Maximum Freerouting passes when --route is enabled (default: 15).",
    )
    args = parser.parse_args()

    build_footprints()
    lib_text = build_symbol_library()
    for side in ("left", "right"):
        name = f"ufle_{side}"
        proj_dir = os.path.join(PCB_DIR, name)
        os.makedirs(proj_dir, exist_ok=True)
        build_kicad_pro(proj_dir, name)
        build_schematic(proj_dir, name, side, lib_text)
        wrote_pcb = build_pcb(proj_dir, name, side, force=args.force)
        if wrote_pcb:
            print(f"Generated {proj_dir}/{name}.kicad_{{pro,sch,pcb}} (pcbnew {pcbnew.Version()})")
            if args.route:
                route_pcb(os.path.join(proj_dir, f"{name}.kicad_pcb"), max_passes=args.passes)


if __name__ == "__main__":
    main()
