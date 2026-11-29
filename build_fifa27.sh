#!/usr/bin/env bash
# build_fifa27.sh - Master build pipeline for FIFA 27 NDS (2026/2027 Season)
#
# Never modifies the original FIFA_11.nds or pristine extracted/ files.
# Copies extracted/ -> build/extracted/, injects 2026/2027 rosters, graphics,
# FIFA 27 branding, new DS/DSi icon, Game Code VF7E, console boxart, and
# repacks into FIFA_27.nds using ndstool.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$ROOT_DIR/.venv/bin/python"

if [[ ! -x "$PYTHON" ]]; then
  echo "[ERROR] Python venv not found at $PYTHON" >&2
  exit 1
fi

echo "=== FIFA 27 NDS Build Pipeline ==="

# 1. Ensure pristine extracted/ directory exists
if [[ ! -d "$ROOT_DIR/extracted/data" ]]; then
  echo "[1/4] Unpacking original ROM into extracted/..."
  "$PYTHON" "$ROOT_DIR/scripts/unpack.py"
else
  echo "[1/4] Using existing pristine extracted/ directory."
fi

# 2. Prepare clean working copy in build/extracted/
echo "[2/4] Preparing clean working copy in build/extracted/..."
rm -rf "$ROOT_DIR/build/extracted"
mkdir -p "$ROOT_DIR/build"
cp -a "$ROOT_DIR/extracted" "$ROOT_DIR/build/extracted"

# 3. Inject 2026/2027 rosters, ratings, transfers, team names, graphics & FIFA 27 branding
echo "[3/4] Injecting 2026/2027 rosters, graphics & FIFA 27 branding..."
"$PYTHON" "$ROOT_DIR/scripts/inject_rosters.py" \
  --patch "$ROOT_DIR/data_26_27/rosters_26_27.json" \
  --target "$ROOT_DIR/build/extracted/data/DATA"

"$PYTHON" "$ROOT_DIR/scripts/inject_gfx.py" \
  --custom-dir "$ROOT_DIR/data_26_27/gfx_custom" \
  --target "$ROOT_DIR/build/extracted/data/DATA"

"$PYTHON" "$ROOT_DIR/scripts/inject_stadium_gfx.py" \
  --target "$ROOT_DIR/build/extracted/data/DATA"

"$PYTHON" "$ROOT_DIR/scripts/inject_leagues.py" \
  --target "$ROOT_DIR/build/extracted/data/DATA" \
  --logos-dir "$ROOT_DIR/data_26_27/gfx_custom/league_logos"

"$PYTHON" "$ROOT_DIR/scripts/inject_interface_bg.py" \
  --target "$ROOT_DIR/build/extracted/data/DATA" \
  --save-previews

"$PYTHON" "$ROOT_DIR/scripts/inject_title_footballers.py" \
  --target "$ROOT_DIR/build/extracted/data/DATA" \
  --save-previews

"$PYTHON" "$ROOT_DIR/scripts/inject_branding_27.py" \
  --extracted-dir "$ROOT_DIR/build/extracted"

"$PYTHON" "$ROOT_DIR/scripts/inject_spanish_commentary.py" \
  --audio-dir "$ROOT_DIR/data_26_27/audio_es" \
  --target "$ROOT_DIR/build/extracted/data/DATA"

BASE_ROM="$ROOT_DIR/FIFA_11.nds"
if [[ ! -f "$BASE_ROM" ]]; then
  BASE_ROM="$ROOT_DIR/FIFA _11.nds"
fi

# 4. Repack into DSi-Enhanced FIFA_27.nds (preserving retail layout + decrypted ARM9i/ARM7i)
echo "[4/4] Repacking DSi-Enhanced FIFA_27.nds..."
"$PYTHON" "$ROOT_DIR/scripts/repack.py" \
  --src "$ROOT_DIR/build/extracted" \
  --base-rom "$BASE_ROM" \
  --out "$ROOT_DIR/FIFA_27.nds"

echo ""
echo "=== Verification (ndstool -i FIFA_27.nds) ==="
ndstool -i "$ROOT_DIR/FIFA_27.nds" | grep -E "Game title|Game code|Maker code|Unit code|Logo CRC|Header CRC|Banner CRC|English banner"
echo "=== Build Complete: $ROOT_DIR/FIFA_27.nds ==="
