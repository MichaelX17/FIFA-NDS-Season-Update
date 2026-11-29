#!/usr/bin/env python3
"""
apply_patch.py - Apply FIFA 27 NDS xdelta patch to a clean FIFA 11 (USA) ROM.
"""

import argparse
import sys
from pathlib import Path

try:
    import pyxdelta
except ImportError:
    print("Error: pyxdelta is not installed. Run: pip install pyxdelta", file=sys.stderr)
    sys.exit(1)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE = ROOT / "FIFA_11.nds" if (ROOT / "FIFA_11.nds").is_file() else ROOT / "FIFA _11.nds"
DEFAULT_PATCH = ROOT / "patches" / "FIFA_27_v1.0.xdelta"
DEFAULT_OUT = ROOT / "FIFA_27.nds"


def main():
    parser = argparse.ArgumentParser(description="Apply FIFA 27 xdelta patch to FIFA 11.")
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE, help="Path to FIFA 11 (USA) clean .nds ROM")
    parser.add_argument("--patch", type=Path, default=DEFAULT_PATCH, help="Path to .xdelta patch")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output path for patched ROM")
    args = parser.parse_args()

    if not args.base.is_file():
        print(f"[ERROR] Clean ROM not found at: {args.base}", file=sys.stderr)
        sys.exit(1)

    if not args.patch.is_file():
        print(f"[ERROR] Patch not found at: {args.patch}", file=sys.stderr)
        sys.exit(1)

    print(f"Applying patch '{args.patch.name}' onto '{args.base.name}'...")
    pyxdelta.decode(str(args.base), str(args.patch), str(args.out))

    size_mb = args.out.stat().st_size / (1024 * 1024)
    print(f"[SUCCESS] Successfully created '{args.out.name}' ({size_mb:.2f} MiB)!")


if __name__ == "__main__":
    main()
