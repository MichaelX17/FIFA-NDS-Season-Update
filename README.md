# FIFA NDS Season Update (Project FIFA NDS)

[![Platform: Nintendo DS](https://img.shields.io/badge/Platform-Nintendo%20DS%20%7C%20DSi%20Enhanced-blue.svg)](#hardware--emulator-compatibility)
[![Current Season: 2026/2027](https://img.shields.io/badge/Current%20Season-2026%2F2027%20(FIFA%2027)-brightgreen.svg)](#-current-edition-fifa-27-20262027-season)
[![License: Fan Community Mod](https://img.shields.io/badge/License-Community%20Mod-orange.svg)](#-legal-disclaimer)

The definitive, ongoing community platform dedicated to keeping handheld football alive on the **Nintendo DS**. 

**FIFA NDS Season Update** is an annual, total-conversion modding initiative that modernizes FIFA on Nintendo DS season-by-season. By combining reverse-engineered database tools, bespoke graphic asset pipelines, authentic audio DSP, and retail DSi-Enhanced hardware patching, this project brings current world football to Nintendo's dual-screen classic.

---

## 🧭 Project Philosophy

1. **Annual Handheld Football Preservation**:
   While official handheld releases ended years ago, Nintendo DS remains one of the greatest portable gaming systems in history. This project exists to ensure DS players can enjoy current real-world football squads every single season.
2. **100% Quality & Authenticity (No Lazy Shortcuts)**:
   - Every single team in the ROM is individually overhauled (no untouched relic squads, no phantom duplicates).
   - Real, authentic tactical lineups, accurate squad numbers, and realistic modern attributes.
   - Clean, pixel-perfect logos, modern jerseys, and immersive commentary.
3. **Hardware-First Compatibility**:
   Every build is verified to run not just on PC/mobile emulators, but natively on authentic hardware (**Nintendo DS, DS Lite, DSi, DSi XL, and Nintendo 3DS/2DS**) via TWiLight Menu++ and flashcards.
4. **Clean, Open Community Tooling**:
   Anyone can play instantly via standard `.xdelta` drag-and-drop patching, and any modder can inspect, modify, or extend the open source Python pipeline for future seasons.

---

## ⚽ Current Edition: FIFA 27 (2026/2027 Season)

The active release transforms the base game into **FIFA 27**:

- **Database Overhaul (533 / 533 Teams — 100% Complete)**:
  - Over **10,400 unique players** updated with modern transfers, updated market ratings, authentic positions, and strict 4-3-3 tactical lineups.
  - Zero duplicate players across the entire game database.
- **Official 2026/2027 Crests & Logos**:
  - 468 custom & official club crests, including all 39 National Team FA federations and lower divisions.
  - 16 modern league logos and 55 updated league title strings.
- **2026/2027 Kits**:
  - Over **1,060 updated Home and Away kits**, including authentic 2026/27 leaked/pre-match designs (AC Milan, FC Barcelona, Inter Milan, Real Madrid, etc.).
- **High-Energy Spain Spanish Commentary**:
  - Replaces the 55 German audio slots with rapid-fire Spain Spanish (`es-ES`) commentary clips mastered with broadcast headset equalization, natural compression, dynamic goal shouts, and authentic stadium crowd bleed.
- **Modernized Visuals & Interface**:
  - Custom geometric EA FIFA 27 title branding, obsidian & neon-emerald interface backgrounds, modern turf and stadium textures, and updated cover footballers (Lamine Yamal, Kylian Mbappé, Erling Haaland, etc.).
- **DSi-Enhanced (`unitCode = 0x02`, `VF7E`)**:
  - Preserves full DSi TWL SDK 5.4 architecture (`ARM9i`/`ARM7i`) with modcrypt cleanly removed. Automatically creates independent `FIFA_27.sav` files without overwriting original saves.

---

## 🎮 How to Apply the Mod

You can update your copy using either of two methods:

```
┌────────────────────────────────────────────────────────┐
│  Choose your preferred method:                         │
│                                                        │
│  [Method 1] .xdelta Patch  -> Fastest (1 min, web/GUI) │
│  [Method 2] .sh Build Pipeline -> From source / modding │
└────────────────────────────────────────────────────────┘
```

---

### Method 1: Applying the `.xdelta` Patch (Recommended for Players)

*No installations or programming knowledge needed. Works in any web browser on Windows, Mac, Linux, Android, or iOS.*

#### Step 1: Requirements
- A clean dump of your original **FIFA 11 (USA)** ROM for Nintendo DS (`FIFA_11.nds`, Game Code: `VELE`).
- The patch file: `patches/FIFA_27_v1.0.xdelta` (located in the [`patches/`](patches/) directory or on the [GitHub Releases](../../releases) page).

#### Step 2: Apply the Patch
1. Open an online patcher in your web browser:
   - [RomPatcher.js (Marc Robledo)](https://www.marcrobledo.com/RomPatcher.js/) *(Recommended)*
   - [Hack64 Web Patcher](https://hack64.net/tools/patcher.php)
2. In **ROM file**, choose your clean `FIFA_11.nds` (or `FIFA 11 (USA).nds`).
3. In **Patch file**, select `FIFA_27_v1.0.xdelta`.
4. Click **Apply patch**.
5. Save the resulting file as **`FIFA_27.nds`**.

*(CLI alternative: if you have `pyxdelta` or `xdelta3` installed, run `python scripts/apply_patch.py` or `xdelta3 -d -s "FIFA_11.nds" patches/FIFA_27_v1.0.xdelta FIFA_27.nds`).*

---

### Method 2: Local Build Pipeline via `./build_fifa27.sh` (For Modders)

*Use this method if you want to inspect, tweak, or extend rosters, textures, commentary, or rebuild the ROM from scratch.*

#### Prerequisites
- **Linux / macOS / WSL (Windows Subsystem for Linux)**
- **Python 3.10+**
- **ndstool** & **ffmpeg** installed on your system:
  - *Arch Linux:* `sudo pacman -S ndstool ffmpeg`
  - *Ubuntu / Debian:* `sudo apt install ffmpeg` *(and obtain `ndstool` from devkitPro / package manager)*
  - *Fedora:* `sudo dnf install ffmpeg`

#### Step-by-Step Build Guide:

1. **Clone the repository**:
   ```bash
   git clone https://github.com/<your-username>/FIFA-NDS-Season-Update.git
   cd FIFA-NDS-Season-Update
   ```

2. **Set up the Python virtual environment**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Provide your clean FIFA 11 base ROM**:
   Place your clean, uncompressed copy of `FIFA_11.nds` (USA, Game Code `VELE`) directly into the project root directory:
   ```text
   FIFA-NDS-Season-Update/
   ├── FIFA_11.nds        <-- Place your clean ROM here
   ├── build_fifa27.sh
   ├── data_26_27/
   ├── scripts/
   └── ...
   ```

4. **Execute the master build script**:
   ```bash
   chmod +x build_fifa27.sh
   ./build_fifa27.sh
   ```

5. **Output**:
   The script will unpack the base files, inject rosters, graphics, stadium art, audio streams, and metadata, and cleanly repack a retail-aligned DSi-Enhanced **`FIFA_27.nds`** (along with boxart and verification checksums).

---

## 🕹️ Hardware & Emulator Setup

### Real Hardware (Nintendo DSi / DSi XL / 3DS / 2DS)
1. Copy **`FIFA_27.nds`** into your SD card ROMs folder (e.g., `sd:/roms/nds/`).
2. Copy **`boxart/VF7E.png`** into `sd:/_nds/TWiLightMenu/boxart/` for the official console cover art.
3. In **TWiLight Menu++**:
   - The game will show up with the custom FIFA 27 Home Menu icon and title.
   - Run in **Default** or **DSi mode** (both work natively with full TWL SDK 5.4 support).
   - On the very first launch, `nds-bootstrap` will display `"Please wait..."` for a few seconds while it generates the cache, then boot straight into the pitch!

### Emulators
- **melonDS** (Recommended): Plays out of the box in both DS and DSi Mode.
- **DeSmuME**: Plays out of the box in DS Mode.
- **Delta (iOS)** / **RetroArch (melonDS DS core)**: Fully compatible.

---

## 📁 Repository Structure

```text
FIFA-NDS-Season-Update/
├── boxart/                 # High-definition & 128x115 console cover art (VF7E.png)
├── data_26_27/             # Raw 2026/27 database, crests, kits, audio & UI assets
│   ├── audio_es/           # 55 mastered Spain Spanish commentary audio clips
│   ├── gfx_custom/         # Custom crests, league logos, backgrounds & title players
│   └── rosters_26_27.json  # Complete 533-team roster definitions & lineups
├── patches/                # Distributed .xdelta community patch files
│   └── FIFA_27_v1.0.xdelta
├── scripts/                # Python injection, audio DSP, and ROM repacking toolchain
│   ├── apply_patch.py      # Quick xdelta patch application utility
│   ├── create_patch.py     # Xdelta diff patch builder
│   ├── inject_rosters.py   # Database injector (players, teams, formations)
│   ├── inject_gfx.py       # Crests & kits injector
│   ├── inject_branding_27.py# UI text, title logos, banner & header metadata
│   └── repack.py           # Retail DSi-Enhanced binary layout repacker
├── build_fifa27.sh         # Master automated build script
├── requirements.txt        # Python dependency manifest
└── README.md
```

---

## 🤝 Contributing & Future Seasons

Want to contribute to the next season update or suggest updated transfers/kits?
- **Issues & Discussions**: Report bugs, rating suggestions, or missing transfers.
- **Pull Requests**: Pull requests improving team data, kits, or tooling are welcome!

---

## ⚖️ Legal Disclaimer

This repository contains **only** original fan-made community modifications, reverse-engineered scripts, open-source data tables, and differential patch files. **No copyrighted game ROMs, proprietary Nintendo BIOS files, or original EA Sports binaries are hosted in this repository.**

To utilize this project, players must own a legally acquired physical or digital copy of the original *FIFA Soccer 11 (USA)* game cartridge for Nintendo DS. All trademarks, game titles, and club intellectual property belong to their respective copyright holders.
