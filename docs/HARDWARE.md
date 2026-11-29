# Ufle Hardware & Build Guide

> [!WARNING]
> **WIP — Untested Design (No Release Yet):** No PCBs, plates, keycaps, or firmware builds from this repository have been physically fabricated or tested yet. Do not order boards expecting a proven production revision until a tagged release is published.

Complete electrical, mechanical, fabrication, 3D-printing, and assembly reference for **Ufle v1.0** (*Sofle by Uzeda*) — a split wireless low-profile Kailh Choc V1 keyboard.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    BAT["3.7V LiPo (401230 / 501230)\nJST-PH R/A S2B-PH-K-S (J2)"] --> SW["MSK12C02 Slide Switch\n(SW_PWR, B.Cu)"]
    SW -->|"BATT_SW -> Pin 24 (RAW/B+)"| MCU["SuperMini nRF52840 / nice!nano v2\n(U1, Inverted Drop-In on B.Cu)"]
    RST["3x6mm Tactile Reset\n(SW_RST, B.Cu)"] -->|"RST / GND"| MCU
    MCU -->|"SPI0 (MOSI, SCK, CS) + VCC\n+ C_BULK 10uF"| NV["nice!view 5-Pin SPI\n(J1, F.Cu, Both Halves)"]
    MCU -->|"5 Rows x 6/7 Cols (col2row)"| MAT["29x Kailh Choc V1 Hotswap\n+ 1N4148W SOD-123 Diodes"]
    MCU -->|"P1.04, P1.06 (Left)"| ENC["Vertical Alps EC11\n+ Push RC(4,0)"]
    MCU -->|"COL6 P1.04 + ROW0..4 (Right)"| JOY["ALPS SKRHAAE010 5-Way\n+ 5x 1N4148W Diodes"]
    MCU -->|"SPI3 P0.10 + VCC\n+ C_DEC1 100nF"| RGB["7x SK6812MINI-E\nReverse-Mount RGB"]
    MCU -->|"PWM0 P0.09 -> R_GATE/R_PD -> Q1"| BL["4x 0805 Backlight LEDs\n+ 220R Resistors"]
```

### Key Engineering Decisions

- **Inverted face-up drop-in controller (`B.Cu` + U-notch):** The castellated `SuperMini nRF52840` / `nice!nano v2` mounts against `B.Cu` with its components facing **up** (`+Z`) through a `9.60 × 34.20 mm` open-top PCB U-notch:
  - Only the controller's `1.08 mm` flat back sits below `B.Cu` (**`+0.72 mm` air gap** above the `1.80 mm` honeycomb bottom plate — zero desk protrusion).
  - The USB-C receptacle pokes `+1.48 mm` above `F.Cu`, flush with the top PCB edge and dead-center inside the case USB-C window.
  - The ceramic 2.4 GHz BLE antenna sits completely over **free air** inside the U-notch (with an extra copper keepout south of the notch) for maximum wireless range.
  - `5.52 mm` remains between the top of the USB-C shell and the `nice!view` PCB (`Z = 7.00 mm`) for a `401230` (`4.0 mm`) or `501230` (`5.0 mm`) LiPo battery.
- **Zero castellated PCB surcharge:** The controller module itself is castellated; the Ufle PCB uses standard flat `B.Cu` SMD pads (`1.70 × 1.40 mm` centered at `±8.12 mm`, `2.54 mm` pitch), keeping fabrication at standard 2-layer pricing.
- **Direct `Pin 24 (RAW/B+)` battery routing:** On both `SuperMini nRF52840` and `nice!nano v2`, Pin 24 (`RAW`) is tied internally to `B+`. Routing `BATT_SW` directly into Pin 24 eliminates jumper wires and buried pads beneath the USB-C shell.
- **Zero-pin-loss 18-GPIO budget:** Every peripheral fits on the 18 outer castellated GPIOs (`P0.13` `ext-power` and `VDDH` battery sensing are internal to the module, and `&uicr { nfct-pins-as-gpios; };` is enabled in [boards/shields/ufle/ufle.dtsi](../boards/shields/ufle/ufle.dtsi) so `P0.09` and `P0.10` operate as standard GPIOs on factory-fresh nRF52840 chips).

---

## 2. Visual PCB Reference

| Left PCB — Top (`F.Cu`) | Right PCB — Top (`F.Cu`) | Left PCB — Bottom (`B.Cu`) |
| :---: | :---: | :---: |
| ![Left PCB Top](images/ufle_left_pcb_top.jpg) | ![Right PCB Top](images/ufle_right_pcb_top.jpg) | ![Left PCB Bottom](images/ufle_left_pcb_bottom.jpg) |

---

## 3. Exact Pinouts

### 3.1 Controller `U1` (`SuperMini nRF52840` / `nice!nano v2`)

Synchronized 1:1 with [`ufle.dtsi`](../boards/shields/ufle/ufle.dtsi), [`ufle_left.overlay`](../boards/shields/ufle/ufle_left.overlay), and [`ufle_right.overlay`](../boards/shields/ufle/ufle_right.overlay):

| Pin | Label | nRF52840 | Left Half (`ufle_left`) | Right Half (`ufle_right`) |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `D1 / TX` | `P0.06` | `NV_CS` (`nice!view` CS) | `NV_CS` (`nice!view` CS) |
| 2 | `D0 / RX` | `P0.08` | `ROW0` | `ROW0` |
| 3–4 | `GND` | `GND` | `GND` | `GND` |
| 5 | `D2` | `P0.17` | `NV_MOSI` (`nice!view` SDA) | `NV_MOSI` (`nice!view` SDA) |
| 6 | `D3` | `P0.20` | `NV_SCK` (`nice!view` SCL) | `NV_SCK` (`nice!view` SCL) |
| 7 | `D4` | `P0.22` | `ROW1` | `ROW1` |
| 8 | `D5` | `P0.24` | `ROW2` | `ROW2` |
| 9 | `D6` | `P1.00` | `ROW3` | `ROW3` |
| 10 | `D7` | `P0.11` | `ROW4` | `ROW4` |
| 11 | `D8` | `P1.04` | `ENC_A` (EC11 Phase A) | `COL6` (5-way COM → `RC(*,7)`) |
| 12 | `D9` | `P1.06` | `ENC_B` (EC11 Phase B) | *(unconnected / spare)* |
| 13 | `D10` | `P0.09` | `BL_PWM` (`PWM0 CH0`) | `BL_PWM` (`PWM0 CH0`) |
| 14 | `D16` | `P0.10` | `RGB_DATA` (`SPI3 MOSI`) | `RGB_DATA` (`SPI3 MOSI`) |
| 15 | `D14` | `P1.11` | `COL5` | `COL5` (`RC(*,13)`) |
| 16 | `D15` | `P1.13` | `COL4` | `COL4` (`RC(*,12)`) |
| 17 | `D18 / A0` | `P1.15` | `COL3` | `COL3` (`RC(*,11)`) |
| 18 | `D19 / A1` | `P0.02` | `COL2` | `COL2` (`RC(*,10)`) |
| 19 | `D20 / A2` | `P0.29` | `COL1` | `COL1` (`RC(*,9)`) |
| 20 | `D21 / A3` | `P0.31` | `COL0` | `COL0` (`RC(*,8)`) |
| 21 | `VCC` | `P0.13` FET | Switched 3.3 V (`ext-power`) | Switched 3.3 V (`ext-power`) |
| 22 | `RST` | `nRESET` | `SW_RST` (to `GND`) | `SW_RST` (to `GND`) |
| 23 | `GND` | `GND` | `GND` | `GND` |
| 24 | `RAW / B+` | Battery + | `BATT_SW` (via `SW_PWR`) | `BATT_SW` (via `SW_PWR`) |

> [!IMPORTANT]
> **Orientation check for `U1` (inverted face-up drop-in):**
> Hold the PCB **bottom-side-up (`B.Cu`)** with the U-notch at the **top**. Drop the `SuperMini nRF52840` **components-down into the U-notch** so the USB-C receptacle pokes through toward `F.Cu` and the controller's flat back faces up toward you. Viewed from `F.Cu` (top of PCB), the USB-C port faces UP at the top edge, Pins `1–12` sit on the **left** (`-8.12 mm`), and Pins `24–13` sit on the **right** (`+8.12 mm`).

### 3.2 `nice!view` 5-Pin SPI Header (`J1`)

Official `nice!view` pinout (display glass facing up, 5-pin header along bottom edge, left-to-right on `F.Cu`):

| Pin | Pad Shape | Signal | Net | MCU Pin |
| :-: | :--- | :--- | :--- | :--- |
| **1** | Square | `MOSI` (SDA) | `NV_MOSI` | `P0.17` (Pin 5) |
| **2** | Round | `SCK` (SCL) | `NV_SCK` | `P0.20` (Pin 6) |
| **3** | Round | `VCC` (+3.3 V) | `VCC` | Pin 21 (`ext-power`) |
| **4** | Round | `GND` | `GND` | Pins 3, 4, 23 |
| **5** | Round | `CS` | `NV_CS` | `P0.06` (Pin 1) |

### 3.3 Right 5-Way Switch (`SW_JOY`, `ALPS SKRHAAE010`)

Matches official Alps Alpine Drawing No. 1 (`X = ±3.575 mm`, `Y = -1.425 / 0 / +1.425 mm` + 2× solder anchors at `(0, ±4.05)`):

| Pin | Direction | Net | Diode → Row | ZMK Matrix |
| :-: | :--- | :--- | :--- | :--- |
| **1** | UP (Dir A) | `SW_JOY0` | `D_J0` → `ROW0` | `RC(0,7)` |
| **2** | CENTER PUSH | `SW_JOY4` | `D_J4` → `ROW4` | `RC(4,7)` |
| **3** | DOWN (Dir C) | `SW_JOY1` | `D_J1` → `ROW1` | `RC(1,7)` |
| **4** | RIGHT (Dir B) | `SW_JOY3` | `D_J3` → `ROW3` | `RC(3,7)` |
| **5** | COMMON | `COL6` | *(direct to `P1.04`)* | Col 7 |
| **6** | LEFT (Dir D) | `SW_JOY2` | `D_J2` → `ROW2` | `RC(2,7)` |

---

## 4. Bill of Materials (Both Halves Combined)

Machine-readable CSV with LCSC part numbers and unit costs: **[`pcb/BOM.csv`](../pcb/BOM.csv)**.

| Qty | Designators | Component | Package / Spec | Notes |
| :-: | :--- | :--- | :--- | :--- |
| 2 | `U1` | `SuperMini nRF52840` or `nice!nano v2` | 24-pin Pro Micro castellated | Inverted face-up drop-in on `B.Cu` through U-notch |
| 2 | `J1` | `nice!view` 5-pin SPI display | `LS011B7DH03` + 5-pin 2.54 mm female socket | 5-pin SPI only (`1=MOSI..5=CS`) |
| 58 | `SW_*` | Kailh Choc V1 switches (`PG1350`) | + 58× `CPG135001S30` hotswap sockets | 19.05 mm pitch, 29 per half |
| 64 | `D_*`, `D_ENC`, `D_J*` | `1N4148W` fast switching diode | `SOD-123` (`B.Cu`, LCSC `C81598`) | 30 left + 34 right (full anti-ghosting) |
| 1 | `SW_ENC` | Vertical rotary encoder + knob | `Alps EC11` / `EC11E` (5-pin w/ switch, 15 mm shaft) | Left half only; STL in [`case/controls/ufle_ec11_knob.stl`](../case/controls/ufle_ec11_knob.stl) |
| 1 | `SW_JOY` | 5-way tactile navigation switch | `ALPS SKRHAAE010` (`F.Cu`) | Right half only; STL in [`case/controls/ufle_5way_cap.stl`](../case/controls/ufle_5way_cap.stl) |
| 14 | `LED1`–`LED7` | Reverse-mount addressable RGB LED | `SK6812MINI-E` (`B.Cu`, LCSC `C5149201`) | 7/half; dog-bone PCB windows; **Pin 3 (`GND`) notched** |
| 2 | `C_BULK` | `10 µF` 10 V X5R/X7R capacitor | `0805` (`B.Cu`, LCSC `C15850`) | Bulk `VCC`–`GND` bypass beside `J1` / `U1` |
| 2 | `C_DEC1` | `100 nF` 16 V X7R capacitor | `0805` (`B.Cu`, LCSC `C49678`) | Local `VCC`–`GND` bypass beside `LED1` |
| 8 | `D_BL1`–`D_BL4` | Single-color backlight LED | `0805` (`B.Cu`) | 4/half; cathode bar marked on `B.SilkS` |
| 8 | `R_BL1`–`R_BL4` | `220 Ω` 1/8 W resistor | `0805` (`B.Cu`, LCSC `C17557`) | 4/half; current limit for backlight LEDs |
| 2 | `Q1` | Low-side N-MOSFET | `AO3400A` or `2N7002` (`SOT-23`, `B.Cu`, LCSC `C20917`) | PWM backlight low-side switch |
| 2 | `R_GATE` | `100 Ω` 1/8 W resistor | `0805` (`B.Cu`, LCSC `C17408`) | Gate series resistor on `P0.09` |
| 2 | `R_PD` | `10 kΩ` 1/8 W resistor | `0805` (`B.Cu`, LCSC `C17414`) | Gate pull-down (keeps BL off in reset/sleep) |
| 2 | `SW_PWR` | Side-actuated SPDT slide switch | `MSK12C02` (`B.Cu`, LCSC `C431540`) | Top-outer edge (`±120.77, -1.75`) w/ 2× `Ø0.85` NPTH bosses |
| 2 | `SW_RST` | 2-pin SMD tactile reset button | `3 × 6 mm` (`B.Cu`, LCSC `C2936178`) | Aligned with bottom plate reset hex (`±120.77, -38.00`) |
| 2 | `J2` | Right-angle 2-pin battery header | `S2B-PH-K-S` 2.0 mm R/A (`F.Cu`, LCSC `C295747`) | `4.5 mm` height; Pin 1 (sq) = `BAT+`, Pin 2 = `GND` |
| 2 | *(external)* | `3.7 V` LiPo battery w/ JST-PH | `401230` (150 mAh) or `501230` (180 mAh) | Fits under `nice!view` above drop-in `U1` (insulate with Kapton) |
| 14 | `H1–H5`, cover | M2 fasteners & heat-set inserts | 10× M2×6/8 mm case screws + 4× M2×3 mm inserts/screws | Clamps bottom plate, PCB, top plate & `nice!view` cover |

---

## 5. Mechanical Dimensions & Verified Clearances

- **PCB outline:** `138.27 × 113.14 mm` per half (exact mirror symmetry, matches the Ufle honeycomb plates and standard low-profile Sofle mounting pattern).
- **Mounting holes (5 per half):** Left `(-120.77, -18.95)` Ø3.1, `(-120.77, -57.05)` Ø2.5, `(-64.25, -68.86)` Ø3.1, `(-43.88, -16.47)` Ø3.1, `(-20.34, -81.00)` Ø2.5 (mirrored on right).

| Subsystem | Measured Envelope | Adjacent Boundary | Verified Clearance |
| :--- | :--- | :--- | :---: |
| **`U1` under-PCB back** | `1.08 mm` below `B.Cu` | `1.80 mm` bottom plate / stock case floor | **`+0.72 mm`** |
| **`U1` USB-C through U-notch** | `+1.48 mm` above `F.Cu` (`9.60 mm` notch) | `nice!view` PCB at `Z = +7.00 mm` | **`+5.52 mm`** (fits `401230`/`501230` LiPo) |
| **`J2` (`S2B-PH-K-S` R/A)** | `4.51 mm` above `F.Cu` | `4.80 mm` (`nodisplay`) / `6.20 mm` (`niceview`) | **`+0.29 mm` / `+1.69 mm`** |
| **`SW_PWR` (`MSK12C02`)** | `1.48 mm` below `B.Cu`; nub `+1.12 mm` past edge | `1.80 mm` floor; top-outer edge access | **`+0.32 mm`** Z · **`+1.12 mm`** projection |
| **Control caps (`EC11` / `5-Way`)** | EC11 Ø7.60 M7 counterbore; 5-way `8.0 mm` neck | `8.40 mm` controls wedge + `12°` tilt | Full clearance across press & 4-way tilt |

---

## 6. 3D Printing Case, Keycaps & Controls

All STLs are pre-generated in [`case/`](../case/) from pure FreeCAD B-Rep source in [`generate/`](../generate/):

| Folder | Parts | Recommended Print Settings (0.4 mm Nozzle, PLA/PETG) |
| :--- | :--- | :--- |
| **[`case/plates/`](../case/plates/)** | Bottom honeycomb plates (`left`/`right`), 4 top-plate variants (`nodisplay`, `nodisplay_controls`, `niceview`, `niceview_controls`), and `ufle_niceview_cover.stl` (print 2×) | `0.20 mm` layers, 3 perimeters, 100% infill. Bottom plates & `nice!view` cover print flat with **zero supports** (`nice!view` cover prints top-face-down). Top plates use snug build-plate-only supports strictly inside the hollow tower cavity. |
| **[`case/keycaps/`](../case/keycaps/)** | `ufle_keycap_ghost_hex.stl` (`0.40 mm` skin), `_bright.stl` (`0.30 mm` skin), `_homing.stl` (recessed hex ring), `_homing_perf*.stl` (perforated tactile variants), and `_sampler.stl` | `0.10 mm` layers (`0.20 mm` first layer), 3 perimeters, 100% infill, **top-face-down on smooth PEI**, zero supports. Print the sampler first to tune stem fit. |
| **[`case/controls/`](../case/controls/)** | `ufle_ec11_knob.stl` (left) & `ufle_5way_cap.stl` (right) | `0.10 mm` layers, 3 perimeters, 100% infill, zero supports. |

If you own a **Prusa MK4S** or **MK4S MMU3**, [`generate/slice_prusa.py`](../generate/slice_prusa.py) batch-generates multi-object `.3mf` beds (with built-in hex-grille `SupportBlockers` and per-part Cancel Object labels) and `.bgcode` files automatically.

---

## 7. PCB Fabrication (JLCPCB / PCBWay)

| Parameter | Value | JLCPCB Surcharge |
| :--- | :--- | :---: |
| **Layers & Thickness** | 2-layer (`F.Cu`, `B.Cu`), **`1.6 mm`** FR-4 (required for Choc sockets) | $0 |
| **Copper Weight & Finish** | `1 oz` copper, Lead-Free HASL | $0 |
| **Trace / Clearance** | `0.18 mm` signal, `0.25 mm` power, `0.18 mm` clearance (well above `0.127 mm` min) | $0 |
| **Vias & Plated Slots** | `0.52 mm` OD / `0.30 mm` drill; `1.5 × 2.8 mm` plated oval EC11 slots | $0 |
| **Cutouts & U-Notch** | `9.60 × 34.20 mm` open U-notch + 7× `3.40 × 3.00 mm` (`R=0.40 mm` dog-bones) | $0 |
| **Castellated Holes** | **No** (standard SMD pads only) | **$0** |

Estimated bare-PCB cost on JLCPCB: **~$13–$16 USD total for 5 full split pairs (5× left + 5× right)** plus shipping. Order `ufle_left_gerbers.zip` and `ufle_right_gerbers.zip` as two separate items in the same cart.

### Exporting Verified Gerbers

```bash
make verify    # Confirms 0 ERC & 0 DRC (--severity-all) on both halves
make gerbers   # Exports dist/ufle_left_gerbers.zip & dist/ufle_right_gerbers.zip (w/ separate PTH/NPTH drill files)
```

---

## 8. Recommended Assembly & Soldering Order

Work from lowest-profile `B.Cu` SMD parts up to tallest `F.Cu` through-hole parts:

1. **`B.Cu` passives & switches:** Solder all `SOD-123` diodes (match cathode band to Pad 1), `C_BULK` (`10 µF`), `C_DEC1` (`100 nF`), `Q1` (`AO3400A`), `R_GATE`, `R_PD`, `D_BL1–4` (match cathode bar on `B.SilkS`), `R_BL1–4`, `SW_RST`, and `SW_PWR` (`MSK12C02` — seat locating bosses in the 2× `Ø0.85 mm` holes with actuator facing outward through the top edge).
2. **`B.Cu` reverse-mount RGB (`LED1–LED7`):** Use low iron temperature (`270–300 °C`, quick taps) so the plastic lenses do not deform.
   > [!WARNING]
   > On `SK6812MINI-E`, the **physical notched lead is Pin 3 (`GND`)**, NOT Pin 1 (`VDD`). Align the notched corner to the **`B.SilkS` corner bracket** at Pad 3!
3. **`B.Cu` Kailh Choc V1 hotswap sockets (`58×`):** Tack one pad, seat flush against the boss holes, then solder the second pad.
4. **`B.Cu` castellated `SuperMini nRF52840` (`U1` — inverted drop-in):**
   - **Flash test firmware over USB-C first** while the controller is loose on your bench!
   - Hold the PCB bottom-side-up, drop `U1` components-down into the `9.60 × 34.20 mm` U-notch (USB-C poking through toward `F.Cu`, flat back facing you), tack two opposite corners, then solder all 24 outer castellations. No `B+`/`B-` jumper wires are needed (`Pin 24 = RAW/B+`).
5. **`F.Cu` SMD 5-way switch (Right half):** Solder `SW_JOY` (`ALPS SKRHAAE010`), including both mechanical anchor tabs at `(0, ±4.05)` so thumb pressure cannot lift signal pads.
6. **`F.Cu` through-hole headers & encoder:** Solder `J2` (right-angle `S2B-PH-K-S` with shroud opening facing inward across the tower bay), `J1` (`nice!view` 5-pin female socket — keep dead flush!), and `SW_ENC` (vertical `EC11` on the left half).
7. **Pre-power safety checks:**
   > [!CAUTION]
   > Before plugging in any LiPo battery:
   > 1. Apply a strip of **Kapton tape** across the exposed top of `U1` inside the U-notch so the LiPo pouch cannot short against `U1` components.
   > 2. Verify with a multimeter that **`VCC` and `GND` are NOT shorted**.
   > 3. Verify your LiPo JST-PH plug polarity matches the PCB silkscreen (**Pin 1 square pad = `+` Red**, **Pin 2 round pad = `-` Black**). Swap the pins in the plastic JST housing with tweezers if reversed!
8. **Final mechanical assembly:** Snap Choc V1 switches through the top plate into the PCB hotswap sockets, seat `nice!view` onto `J1`, secure the `nice!view` honeycomb cover with 2× M2 screws into the heat-set inserts, bolt the honeycomb bottom plate onto the stack with 5× M2 screws per half, and press-fit the Ghost-Hex keycaps, EC11 knob, and 5-way thumb cap.

---

## 9. 3D CAD Models & Reproducible Pipeline

- **Component STEP Library:** [`pcb/libs/ufle.3dshapes/`](../pcb/libs/ufle.3dshapes/) — 16 STEP models (8 official `kicad-packages3D` / `koktoh/keyswitch_model` models + 8 precision multi-part colored FreeCAD STEP models built via [`generate/build_3d_models.py`](../generate/build_3d_models.py)).
- **Full Split Assembly & STEP Exports:** Run `make 3d` (or download from GitHub Releases) to build `pcb/3d/ufle_{left,right}_pcb.{step,glb}` and the full interactive `pcb/3d/ufle_full_assembly.glb` combining populated PCBs, batteries, plates, covers, control caps, 58 Ghost-Hex keycaps, and M2 fasteners.
