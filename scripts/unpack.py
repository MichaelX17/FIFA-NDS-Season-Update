#!/usr/bin/env python3
"""
unpack.py - Extract a Nintendo DS ROM using ndstool without modifying the original ROM.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def find_default_rom() -> Path:
    for name in ("FIFA_11.nds", "FIFA _11.nds", "fifa11.nds"):
        candidate = WORKSPACE_ROOT / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"Could not find 'FIFA_11.nds', 'FIFA _11.nds' or 'fifa11.nds' in {WORKSPACE_ROOT}"
    )


def unpack_rom(rom_path: Path, out_dir: Path) -> None:
    if not rom_path.is_file():
        raise FileNotFoundError(f"ROM not found: {rom_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "data").mkdir(exist_ok=True)
    (out_dir / "overlay").mkdir(exist_ok=True)

    cmd = [
        "ndstool",
        "-x",
        str(rom_path),
        "-9", str(out_dir / "arm9.bin"),
        "-7", str(out_dir / "arm7.bin"),
        "-y9", str(out_dir / "y9.bin"),
        "-y7", str(out_dir / "y7.bin"),
        "-d", str(out_dir / "data"),
        "-y", str(out_dir / "overlay"),
        "-t", str(out_dir / "banner.bin"),
        "-h", str(out_dir / "header.bin"),
    ]

    print(f"[unpack] Extracting '{rom_path.name}' -> '{out_dir}'...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.strip())
    if result.stderr:
        print(result.stderr.strip(), file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"ndstool extraction failed with exit code {result.returncode}")

    print(f"[unpack] Done. Extracted files are in '{out_dir}'.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Unpack FIFA 11 NDS ROM using ndstool.")
    parser.add_argument(
        "--rom",
        type=Path,
        default=None,
        help="Path to the source .nds ROM (default: FIFA_11.nds, FIFA _11.nds or fifa11.nds).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=WORKSPACE_ROOT / "extracted",
        help="Output directory for extracted files (default: extracted/).",
    )
    args = parser.parse_args()

    rom_path = args.rom if args.rom is not None else find_default_rom()
    unpack_rom(rom_path.resolve(), args.out.resolve())


if __name__ == "__main__":
    main()
