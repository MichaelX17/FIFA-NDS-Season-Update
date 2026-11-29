#!/usr/bin/env python3
"""
create_patch.py - Generate a community .xdelta patch for FIFA 27 NDS.

Compares a pristine FIFA 11 (USA) ROM against FIFA_27.nds and outputs
patches/FIFA_27_v1.0.xdelta, which can be applied via web patchers or delta tools.
"""

import sys
from pathlib import Path

try:
    import pyxdelta
except ImportError:
    print("Error: pyxdelta is not installed. Run: pip install pyxdelta", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
BASE_ROM = ROOT / "FIFA_11.nds" if (ROOT / "FIFA_11.nds").is_file() else ROOT / "FIFA _11.nds"
TARGET_ROM = ROOT / "FIFA_27.nds"
OUTPUT_DIR = ROOT / "patches"
OUTPUT_PATCH = OUTPUT_DIR / "FIFA_27_v1.0.xdelta"


def main():
    if not BASE_ROM.is_file():
        print(f"[ERROR] Base ROM not found: {BASE_ROM.name}")
        print("Please place the clean 'FIFA_11.nds' (USA) in the root directory.")
        sys.exit(1)

    if not TARGET_ROM.is_file():
        print(f"[ERROR] Target ROM not found: {TARGET_ROM.name}")
        print("Run './build_fifa27.sh' first to build FIFA_27.nds.")
        sys.exit(1)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Creating xdelta patch from '{BASE_ROM.name}' to '{TARGET_ROM.name}'...")
    pyxdelta.run(str(BASE_ROM), str(TARGET_ROM), str(OUTPUT_PATCH))

    size_mb = OUTPUT_PATCH.stat().st_size / (1024 * 1024)
    print(f"[SUCCESS] Patch created: {OUTPUT_PATCH} ({size_mb:.2f} MiB)")


if __name__ == "__main__":
    main()
