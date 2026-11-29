# Ufle ZMK Firmware & Keymap Guide

**Ufle** runs **ZMK v0.3** with **[Cormoran DYA Studio](https://studio.dya.cormoran.works/)** runtime configuration, BLE management RPC, battery history tracking, dual **`nice!view`** Sharp Memory displays, a left **Alps EC11** rotary encoder, a right **ALPS SKRHAAE010** 5-way directional switch, **7× SK6812MINI-E** RGB underglow, and **PWM backlight**.

---

## 1. Layers & Keymap Architecture

Defined in [`config/ufle.keymap`](../config/ufle.keymap):

| Layer | Name | Activation | Purpose |
| :-: | :--- | :--- | :--- |
| **0** | `WIN_BASE` | Default (`&to 0` on `LAYER3`) | Primary Windows / Linux QWERTY layout |
| **1** | `MAC_BASE` | `&to 1` on `LAYER3` | macOS layout (`LCTRL` / `LGUI` swap + Globe) |
| **2** | `LAYER1` | Hold left thumb (`&td_accent`) | Arrows, `Home`/`End`/`PgUp`/`PgDn`, media & screen brightness |
| **3** | `LAYER2` | Hold right thumb (`&td_fstate`) | `F1`–`F20` function keys & programming symbols |
| **4** | `LAYER3` | Hold both thumb layer keys | Bluetooth profiles (`0–4`), USB/BLE toggle, RGB/BL controls, Win/Mac switch |
| **5** | `LAYER4` | Double-tap left thumb (`&td_accent`) | One-shot Portuguese accents (`á`, `ã`, `â`, `à`, `é`, `ẽ`, `ê`, `í`, `ó`, `õ`, `ô`, `ú`, `ç`) via mod-morphs |
| **6** | `LAYER5` | Double-tap right thumb (`&td_fstate`) | Persistent Numpad toggle |

### Custom Behaviors & Controls

- **Smart Shift / Caps Word (`&td_caps`):** Tap for sticky `LSHIFT` (`&sk LSHIFT`, 300 ms quick-release); double-tap for `&caps_word`.
- **Left EC11 Rotary Encoder:** Rotation is bound to `&rsr_vol` (runtime-configurable via DYA Studio, default `C_VOL_UP` / `C_VOL_DN`); push switch (`RC(4,0)`) sends `C_MUTE`.
- **Right 5-Way Navigation Switch (`RC(0..4,7)`):** 4-way directional arrows (`UP`, `DOWN`, `LEFT`, `RIGHT`) + center push (`ENTER`).
- **NFC Pins Unlocked for GPIO:** [`boards/shields/ufle/ufle.dtsi`](../boards/shields/ufle/ufle.dtsi) sets `&uicr { nfct-pins-as-gpios; };` so `P0.09` (`PWM0` backlight) and `P0.10` (`SPI3` WS2812 RGB) initialize cleanly on factory-fresh nRF52840 chips.

---

## 2. Power Management & Battery Behavior

Configured in [`config/ufle.conf`](../config/ufle.conf):

- **Deep Sleep:** Enters ultra-low-power deep sleep after **1 hour** idle (`CONFIG_ZMK_IDLE_SLEEP_TIMEOUT=3600000`). Wake on any keypress.
- **Soft Off (Travel Mode):** Hold **`Q` + `S` + `Z`** for **2 seconds** to shut down safely without using the physical slide switch. Wake by pressing the underside reset button (`SW_RST`).
- **Physical Power Cutoff:** Slide `SW_PWR` (`MSK12C02`) at the top-outer edge to physically disconnect the LiPo `B+` rail (`Pin 24 RAW/B+`).
- **Dual `nice!view` + RGB Rail Design:** `CONFIG_ZMK_RGB_UNDERGLOW_EXT_POWER=n` is set intentionally so toggling RGB underglow off never drops the shared `VCC` (`P0.13`) rail feeding both `nice!view` displays. Deep sleep and Soft Off still shut down `ext-power` cleanly.
- **Wireless TX Power:** `+8 dBm` (`CONFIG_BT_CTLR_TX_PWR_PLUS_8=y`) paired with the free-air U-notch BLE antenna keeps split latency rock-solid.

---

## 3. DYA Studio & Bluetooth Management

### Live Remapping via DYA Studio (No Reflashing)
1. Plug the **left (central)** half into your computer over USB-C.
2. Open **[studio.dya.cormoran.works](https://studio.dya.cormoran.works/)** in a Chromium-based browser (Chrome, Brave, Edge) and connect via WebSerial.
3. Remap any key, customize `&rsr_vol` encoder actions, inspect battery history, or manage BLE profiles live.

### On-Keyboard Bluetooth Shortcuts (`LAYER3`)
Hold the left thumb layer key (`&td_accent`) for ~0.5 s, then also hold the right thumb layer key (`&td_fstate`):

| Keys | Action |
| :--- | :--- |
| Left top row: `CAPS`, `1`–`4` | Select Bluetooth profiles `BT_SEL 0` – `BT_SEL 4` |
| Right top row: `6`, `7` | `BT_CLR` (current profile) / `BT_CLR_ALL` (all profiles) |
| Right top row: `8`, `9` | `OUT_USB` / `OUT_BLE` output routing |

> [!NOTE]
> Wait at least **10 seconds** after clearing or changing Bluetooth bonds before resetting or switching power off (`CONFIG_ZMK_SETTINGS_SAVE_DEBOUNCE=10000`) so settings flush to flash.

---

## 4. Building & Flashing

### Automated GitHub Actions Build
Pushing to GitHub (or triggering the workflow manually) runs [`.github/workflows/build.yml`](../.github/workflows/build.yml) using [`build.yaml`](../build.yaml) and produces a `firmware.zip` artifact containing:

- `ufle_left nice_view_adapter nice_view-nice_nano_v2-zmk.uf2` *(central, DYA Studio enabled)*
- `ufle_right nice_view_adapter nice_view-nice_nano_v2-zmk.uf2` *(peripheral)*
- `settings_reset-nice_nano_v2-zmk.uf2` *(bond & settings wipe utility)*

### Flashing via UF2 Bootloader

Plug in one half via USB-C and **double-tap the underside reset button (`SW_RST`)** — the board will mount as a removable USB drive named `NICENANO`.

**Linux (fish / bash):**
```bash
unzip ~/Downloads/firmware.zip -d ~/Downloads/ufle-fw

# Left half (central):
udisksctl mount -b /dev/disk/by-label/NICENANO 2>/dev/null || true
cp ~/Downloads/ufle-fw/*ufle_left*.uf2 /run/media/$USER/NICENANO/ && sync

# Right half (peripheral):
udisksctl mount -b /dev/disk/by-label/NICENANO 2>/dev/null || true
cp ~/Downloads/ufle-fw/*ufle_right*.uf2 /run/media/$USER/NICENANO/ && sync
```

**macOS / Windows:**
Drag and drop the matching `.uf2` file onto the mounted `NICENANO` drive; the controller flashes and reboots automatically.

### Troubleshooting Split Pairing
If the left and right halves stop talking to each other or Bluetooth bonds get stuck:
1. Double-tap `SW_RST` on **both** halves and flash `settings_reset-nice_nano_v2-zmk.uf2` onto both.
2. Reflash `ufle_left` onto the left half and `ufle_right` onto the right half.
3. Turn both halves on within a few seconds of each other — they will re-pair automatically.
