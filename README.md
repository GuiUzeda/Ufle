<div align="center">

# Ufle

**Sofle, reimagined by Uzeda** — an open-source, ultra-low-profile 58-key split wireless Kailh Choc V1 keyboard.

[![Status: WIP — Untested](https://img.shields.io/badge/Status-WIP%20%E2%80%A2%20Untested-D97706)](#status--disclaimer)
[![KiCad 10](https://img.shields.io/badge/KiCad-10.0-314CB0?logo=kicad&logoColor=white)](pcb/)
[![DRC & ERC](https://img.shields.io/badge/ERC%20%2F%20DRC-0%20Errors%20%E2%80%A2%200%20Warnings-2EA44F)](Makefile)
[![ZMK v0.3](https://img.shields.io/badge/Firmware-ZMK%20v0.3%20%2B%20DYA%20Studio-5865F2)](docs/FIRMWARE.md)
[![FreeCAD B-Rep](https://img.shields.io/badge/CAD-FreeCAD%20B--Rep-CB333B)](generate/)
[![License: MIT](https://img.shields.io/badge/License-MIT-F59E0B)](LICENSE)

<br />

<img src="docs/images/ufle_hero.jpg" alt="Ufle v1.0 Assembled Split Wireless Keyboard" width="100%" />

</div>

---

## Status & Disclaimer

> [!WARNING]
> **Work in Progress — No Release Yet / Untested Hardware & Firmware**
>
> This repository is an early **work-in-progress (WIP)** design with **no official release yet**. **Nothing in this repository has been physically fabricated, 3D-printed, assembled, or hardware-tested yet** — all checks so far are digital only (KiCad ERC/DRC and CAD clearance verification).
>
> Do **not** order PCBs or components expecting a verified build until a tagged release is published. Proceed strictly at your own risk if experimenting early.

---

**Ufle** (*Uzeda + Sofle*) is a completely open-source, hardware-as-code split wireless mechanical keyboard designed from first principles for slim ergonomics, zero wasted pins, low fabrication cost, and effortless 3D printability. Every schematic, routed 2-layer PCB, honeycomb plate, Ghost-Hex Choc keycap, control cap, and ZMK overlay is generated reproducibly from code.

---

## Why Ufle?

- **Inverted face-up drop-in controller (`B.Cu` + PCB U-notch):** A castellated `SuperMini nRF52840` or `nice!nano v2` solders directly onto standard `B.Cu` SMD pads with its components facing **up** through a `9.60 × 34.20 mm` open-top U-notch. Only `1.08 mm` sits beneath `B.Cu` (`+0.72 mm` clear of the `1.80 mm` bottom plate), the USB-C port aligns flush at the top edge, the 2.4 GHz BLE antenna radiates over pure air, and **JLCPCB charges $0 castellated-hole fees**.
- **Zero-pin-loss 18-GPIO architecture:** All 58 keys, dual 5-pin SPI `nice!view` Sharp Memory displays, a left vertical **Alps EC11** rotary encoder, a right **Alps SKRHAAE010** 5-way navigation switch, 7× reverse-mount `SK6812MINI-E` RGB underglow LEDs, and a MOSFET-driven PWM backlight fit cleanly on the 18 outer castellated GPIOs — with `Pin 24 (RAW/B+)` switched directly via `SW_PWR` (zero battery jumper wires).
- **Verified zero-violation hardware:** Both halves are generated deterministically from [generate/generate_pcb.py](generate/generate_pcb.py) and pass strict KiCad 10 verification (`--severity-all --all-track-errors`) with **0 ERC errors, 0 ERC warnings, 0 DRC errors, 0 DRC warnings, and 0 unconnected nets**.
- **Complete 3D-printable ecosystem:** Four modular top-plate variants (`nodisplay`, `nodisplay_controls`, `niceview`, `niceview_controls`), honeycomb bottom plates, `nice!view` retaining covers, Ghost-Hex floating Choc V1 keycaps, a fluted EC11 knob, and a 5-way thumb cap — all generated in pure FreeCAD B-Rep and ready to slice in [`case/`](case/).
- **Modern wireless ZMK v0.3 firmware:** Pre-configured with **DYA Studio** live keymap/encoder remapping, 7 layers (Windows/Linux, macOS, Nav/Media, Fn/Symbols, System/BT, Portuguese accents, Numpad), BLE management RPC, and battery history.

---

## Specifications at a Glance

| Feature | Specification |
| :--- | :--- |
| **Layout** | 58-key split columnar-staggered (Sofle geometry, `19.05 mm` pitch, `138.27 × 113.14 mm` / half) |
| **Switches** | Kailh Choc V1 (`PG1350`) with `CPG135001S30` hotswap sockets (`1.6 mm` FR-4) |
| **Controller** | 2× `SuperMini nRF52840` or `nice!nano v2` (inverted drop-in castellated SMD on `B.Cu`) |
| **Displays** | Dual `nice!view` (`LS011B7DH03`) 5-pin SPI (`1=MOSI, 2=SCK, 3=VCC, 4=GND, 5=CS`) |
| **Controls** | Left: Vertical `Alps EC11` encoder + push (`RC(4,0)`) · Right: `ALPS SKRHAAE010` 5-way switch (`RC(0..4,7)`) |
| **Lighting** | 7× `SK6812MINI-E` reverse-mount RGB underglow + 4× `0805` PWM backlight LEDs per half |
| **Power** | Right-angle `S2B-PH-K-S` JST-PH (`4.5 mm` H), `MSK12C02` slide switch, `401230` (150 mAh) or `501230` LiPo |
| **PCB Spec** | 2-layer, `1.6 mm`, `1 oz`, `0.18 mm` track/space, `0.52/0.30 mm` vias (~$13–$16 USD / 5 pairs on JLCPCB) |
| **Firmware** | ZMK v0.3 + Cormoran DYA Studio (`boards/shields/ufle/` & `config/`) |

---

## Visual Gallery

<table>
  <tr>
    <td width="50%">
      <img src="docs/images/ufle_exploded.jpg" alt="Ufle Exploded Mechanical Stackup" />
      <p align="center"><sub><b>Exploded Mechanical Stackup</b> — Honeycomb bottom plate, populated PCB, 401230 LiPo, nice!view + controls top plate, cover, and Ghost-Hex keycaps.</sub></p>
    </td>
    <td width="50%">
      <img src="docs/images/ufle_bottom.jpg" alt="Ufle Underside Honeycomb Clearance" />
      <p align="center"><sub><b>Underside Clearance</b> — Inverted drop-in SuperMini leaves +0.72 mm air gap above the 1.80 mm honeycomb bottom plate with zero USB-C protrusion.</sub></p>
    </td>
  </tr>
</table>

<table>
  <tr>
    <td width="33.3%">
      <img src="docs/images/ufle_left_pcb_top.jpg" alt="Left Populated PCB Top" />
      <p align="center"><sub><b>Left PCB (Top)</b> — EC11 encoder, right-angle JST-PH, nice!view, drop-in USB-C.</sub></p>
    </td>
    <td width="33.3%">
      <img src="docs/images/ufle_right_pcb_top.jpg" alt="Right Populated PCB Top" />
      <p align="center"><sub><b>Right PCB (Top)</b> — ALPS SKRHAAE010 5-way switch, nice!view, Choc V1 sockets.</sub></p>
    </td>
    <td width="33.3%">
      <img src="docs/images/ufle_left_pcb_bottom.jpg" alt="Left Populated PCB Bottom" />
      <p align="center"><sub><b>Left PCB (Bottom)</b> — Flat SuperMini castellations, Choc sockets, RGB, C_BULK/C_DEC1, SW_PWR & SW_RST.</sub></p>
    </td>
  </tr>
</table>

---

## Documentation

| Guide | Contents |
| :--- | :--- |
| **[Hardware & Build Guide](docs/HARDWARE.md)** | System architecture, exact 24-pin MCU & display pinouts, BOM, Z-stackup clearances, JLCPCB specs, 3D printing guide & soldering order |
| **[Bill of Materials (`pcb/BOM.csv`)](pcb/BOM.csv)** | Complete 23-line LCSC-linked spreadsheet with per-half/total quantities, designators & cost estimates |
| **[Firmware & Keymap Guide](docs/FIRMWARE.md)** | All 7 keymap layers, DYA Studio live config, Bluetooth shortcuts, power management & flashing instructions |

---

## Repository Structure

```text
Ufle/
├── README.md
├── LICENSE                        # MIT License
├── Makefile                       # One-command verify, gerbers, case, 3d & release pipeline
├── build.yaml                     # GitHub Actions ZMK firmware build matrix
├── keymap_drawer.config.yaml
├── boards/shields/ufle/           # ZMK shield (synchronized pin-for-pin with PCB)
├── config/                        # ZMK keymap, Kconfig & west.yml (ZMK v0.3 + DYA Studio)
├── docs/
│   ├── HARDWARE.md                # Complete hardware, CAD, fabrication & assembly reference
│   ├── FIRMWARE.md                # ZMK layers, DYA Studio, BLE & flashing reference
│   └── images/                    # Studio renders & populated PCB views
├── pcb/
│   ├── BOM.csv                    # Complete LCSC-linked Bill of Materials
│   ├── libs/
│   │   ├── ufle.kicad_sym         # Self-contained KiCad 10 symbol library
│   │   ├── ufle.pretty/           # Self-contained KiCad 10 footprints
│   │   └── ufle.3dshapes/         # Component STEP library (works out-of-the-box in KiCad 3D)
│   ├── ufle_left/                 # Left half KiCad 10 project (.kicad_pro/.sch/.pcb)
│   └── ufle_right/                # Right half KiCad 10 project (.kicad_pro/.sch/.pcb)
├── case/                          # Ready-to-slice 3D STLs
│   ├── plates/                    # Bottom honeycomb plates, 4x top-plate variants, nice!view cover
│   ├── keycaps/                   # Ghost-Hex Choc V1 keycaps (standard, bright, homing, sampler)
│   └── controls/                  # Fluted EC11 encoder knob & ALPS 5-way thumb cap
└── generate/                      # Reproducible hardware & CAD source of truth
    ├── generate_pcb.py            # Native KiCad 10 pcbnew generator (+ --route Freerouting)
    ├── generate_plate.py          # FreeCAD B-Rep honeycomb bottom plate generator
    ├── generate_top_plate.py      # FreeCAD B-Rep top switch plate & nice!view cover generator
    ├── generate_keycap.py         # FreeCAD B-Rep Ghost-Hex Choc V1 keycap generator
    ├── generate_control_caps.py   # FreeCAD B-Rep EC11 knob & 5-way cap generator
    ├── build_3d_models.py         # Colored multi-part STEP builder & KiCad model attacher
    ├── generate_3d_assembly.py    # Blender full-assembly GLB & studio Cycles renderer
    └── slice_prusa.py             # Batch PrusaSlicer CLI generator (MK4S / MK4S MMU3)
```

---

## Quick Start

### 1. Order PCBs (JLCPCB / PCBWay)
Open [pcb/ufle_left/ufle_left.kicad_pro](pcb/ufle_left/ufle_left.kicad_pro) and [pcb/ufle_right/ufle_right.kicad_pro](pcb/ufle_right/ufle_right.kicad_pro) in KiCad 10, or verify and export ready-to-upload Gerber + separate PTH/NPTH Excellon drill ZIPs in one step:

```bash
make verify    # Runs strict KiCad 10 ERC + DRC (--severity-all) on both halves
make gerbers   # Exports dist/ufle_left_gerbers.zip and dist/ufle_right_gerbers.zip
```

Order both ZIPs as **2 separate PCB items in the same cart**: `2 layers · 1.6 mm FR-4 · 1 oz copper · Lead-Free HASL · Standard SMD (no castellated holes option)`.

### 2. 3D-Print Case, Keycaps & Controls
Slice the ready-to-print STLs directly from [`case/plates/`](case/plates/), [`case/keycaps/`](case/keycaps/), and [`case/controls/`](case/controls/) (recommended print settings in [docs/HARDWARE.md](docs/HARDWARE.md#6-3d-printing-case-keycaps--controls)), or regenerate everything from source:

```bash
make case      # Regenerates all STLs into case/{plates,keycaps,controls}/
make 3d        # Rebuilds component STEPs, PCB STEP/GLB & pcb/3d/ufle_full_assembly.glb
make release   # Verifies ERC/DRC and builds all GitHub Release ZIPs in dist/
```

### 3. Build & Flash ZMK Firmware
Push to GitHub (or manually run the **Build** workflow in Actions) to download `firmware.zip` containing `ufle_left`, `ufle_right`, and `settings_reset` `.uf2` images. See [docs/FIRMWARE.md](docs/FIRMWARE.md) for flashing and DYA Studio setup.

---

## Credits & License

Designed by **Gui Uzeda** and released under the **[MIT License](LICENSE)**.

- Split ergonomic geometry inspired by [SofleKeyboard](https://github.com/SofleKeyboard/SofleKeyboard) (MIT).
- Wireless firmware powered by [ZMK Firmware](https://zmk.dev/) (MIT) and [Cormoran DYA Studio](https://studio.dya.cormoran.works/) modules.
- Component 3D models incorporate open-source geometries from [kicad-packages3D](https://gitlab.com/kicad/libraries/kicad-packages3D) and [koktoh/keyswitch_model](https://github.com/koktoh/keyswitch_model).
