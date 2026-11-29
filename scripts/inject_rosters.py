#!/usr/bin/env python3
"""
inject_rosters.py - Safely inject 2026/2027 roster, player rating, squad transfer,
and club name updates into a working copy of FIFA 11 NDS database files.

Strictly enforces fixed binary record sizes and null-terminated string buffer limits
so no buffer overflows or pointer corruptions can occur.
"""

import argparse
import json
import struct
import unicodedata
from pathlib import Path

from parse_db import (
    MAX_SQUAD_SIZE,
    PLAYER_RECORD_SIZE,
    POS_CATEGORY_REV,
    STAT_NAMES,
    TEAM_RECORD_SIZE,
    pack_nibbles,
    parse_teamnames,
    scale_99_to_15,
    unpack_nibbles,
)

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATCH_JSON = WORKSPACE_ROOT / "data_26_27" / "rosters_26_27.json"
DEFAULT_TARGET_DATA_DIR = WORKSPACE_ROOT / "build" / "extracted" / "data" / "DATA"


def encode_fixed_str(text: str, buf_size: int) -> bytes:
    """
    Encode text to Latin-1 (falling back to ASCII transliteration for unsupported chars),
    safely truncated to (buf_size - 1) bytes and zero-padded to exact buf_size.
    """
    try:
        raw = text.encode("latin1")
    except UnicodeEncodeError:
        normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore")
        raw = normalized
    max_len = buf_size - 1
    if len(raw) > max_len:
        raw = raw[:max_len]
    return raw + b"\x00" * (buf_size - len(raw))


def serialize_teamnames(records: list[dict[str, list[str]]]) -> bytes:
    out = bytearray()
    for rec in records:
        abbrs = rec["abbrs"]
        shorts = rec["shorts"]
        fulls = rec["fulls"]

        out.append(len(abbrs) & 0xFF)
        for s in abbrs:
            out.extend(encode_fixed_str(s, 5))

        out.append(len(shorts) & 0xFF)
        for s in shorts:
            out.extend(encode_fixed_str(s, 13))

        out.append(len(fulls) & 0xFF)
        for s in fulls:
            out.extend(encode_fixed_str(s, 32))
    return bytes(out)


def inject_rosters(patch_path: Path, target_data_dir: Path) -> None:
    if not patch_path.is_file():
        raise FileNotFoundError(f"Patch JSON not found: {patch_path}")

    patch = json.loads(patch_path.read_text(encoding="utf-8"))

    players_path = target_data_dir / "players.dat"
    teams_path = target_data_dir / "teams.dat"
    teamnames_path = target_data_dir / "teamnames.dat"

    for p in (players_path, teams_path, teamnames_path):
        if not p.is_file():
            raise FileNotFoundError(f"Missing target database file: {p}")

    # 1. Patch players.dat
    p_buf = bytearray(players_path.read_bytes())
    num_players = len(p_buf) // PLAYER_RECORD_SIZE
    player_edits = patch.get("player_edits", [])

    for edit in player_edits:
        idx = int(edit["player_idx"])
        if not (0 <= idx < num_players):
            raise ValueError(f"Invalid player_idx {idx} (must be 0..{num_players - 1})")
        off = idx * PLAYER_RECORD_SIZE

        if "face_id" in edit:
            fid = 0xFFFF if edit["face_id"] is None else int(edit["face_id"])
            struct.pack_into("<H", p_buf, off + 2, fid & 0xFFFF)
        if "ea_id" in edit:
            struct.pack_into("<I", p_buf, off + 4, int(edit["ea_id"]) & 0xFFFFFFFF)
        if "first_name" in edit:
            p_buf[off + 8 : off + 25] = encode_fixed_str(edit["first_name"], 17)
        if "last_name" in edit:
            p_buf[off + 25 : off + 42] = encode_fixed_str(edit["last_name"], 17)
        if "nationality" in edit:
            p_buf[off + 0x2A] = int(edit["nationality"]) & 0xFF
        if "hair_color" in edit:
            p_buf[off + 0x2B] = int(edit["hair_color"]) & 0xFF
        if "hair_style" in edit:
            p_buf[off + 0x2C] = max(0, min(6, int(edit["hair_style"])))
        if "skin_tone" in edit:
            p_buf[off + 0x2D] = max(0, min(4, int(edit["skin_tone"])))
        if "height_cm" in edit:
            p_buf[off + 0x2E] = max(140, min(220, int(edit["height_cm"])))
        if "pos_category" in edit:
            cat = edit["pos_category"]
            p_buf[off + 0x30] = POS_CATEGORY_REV[cat] if isinstance(cat, str) else int(cat)
        if "pos_primary" in edit:
            p_buf[off + 0x31] = int(edit["pos_primary"]) & 0xFF
        if "pos_secondary" in edit:
            p_buf[off + 0x32] = int(edit["pos_secondary"]) & 0xFF

        if "shirt_number" in edit or "preferred_foot" in edit:
            cur_byte = p_buf[off + 0x33]
            is_left = bool(cur_byte & 0x80)
            num = cur_byte & 0x7F
            if "preferred_foot" in edit:
                is_left = str(edit["preferred_foot"]).upper().startswith("L")
            if "shirt_number" in edit:
                num = max(1, min(99, int(edit["shirt_number"])))
            p_buf[off + 0x33] = (0x80 if is_left else 0x00) | (num & 0x7F)

        if "stats" in edit or "stats_99" in edit:
            cur_stats = unpack_nibbles(bytes(p_buf[off + 0x34 : off + 0x3D]))
            for k, v in edit.get("stats_99", {}).items():
                if k not in STAT_NAMES:
                    raise ValueError(f"Unknown stat '{k}' in player_idx {idx}")
                cur_stats[k] = scale_99_to_15(v)
            for k, v in edit.get("stats", {}).items():
                if k not in STAT_NAMES:
                    raise ValueError(f"Unknown stat '{k}' in player_idx {idx}")
                cur_stats[k] = max(0, min(15, int(v)))
            p_buf[off + 0x34 : off + 0x3D] = pack_nibbles(cur_stats)

    players_path.write_bytes(bytes(p_buf))

    # 2. Patch teams.dat (squad assignments & shirt numbers)
    t_buf = bytearray(teams_path.read_bytes())
    num_teams = len(t_buf) // TEAM_RECORD_SIZE
    squad_updates = patch.get("squad_updates", [])

    for upd in squad_updates:
        tidx = int(upd["team_idx"])
        if not (0 <= tidx < num_teams):
            raise ValueError(f"Invalid team_idx {tidx} (must be 0..{num_teams - 1})")
        off = tidx * TEAM_RECORD_SIZE

        if "rival_idx" in upd:
            struct.pack_into("<H", t_buf, off + 0x1C, int(upd["rival_idx"]) & 0xFFFF)
        if "ui_colors" in upd:
            # Expect [primary_rgb, secondary_rgb] as (r, g, b) tuples -> BGR555 at 0x20, 0x22
            c1, c2 = upd["ui_colors"]
            bgr1 = 0x8000 | ((c1[2] >> 3) << 10) | ((c1[1] >> 3) << 5) | (c1[0] >> 3)
            bgr2 = 0x8000 | ((c2[2] >> 3) << 10) | ((c2[1] >> 3) << 5) | (c2[0] >> 3)
            struct.pack_into("<HH", t_buf, off + 0x20, bgr1, bgr2)
        if "formation" in upd:
            t_buf[off + 0x3C] = int(upd["formation"]) & 0xFF
        if "players" in upd:
            entries = upd["players"]
            if not (1 <= len(entries) <= MAX_SQUAD_SIZE):
                raise ValueError(f"Team {tidx} squad size must be 1..{MAX_SQUAD_SIZE}")
            t_buf[off + 0x43] = len(entries)
            for slot, item in enumerate(entries):
                pidx = int(item["player_idx"])
                if not (0 <= pidx < num_players):
                    raise ValueError(f"Invalid player_idx {pidx} in team {tidx}")
                struct.pack_into("<H", t_buf, off + 0x48 + slot * 2, pidx)
                if "shirt_number" in item:
                    t_buf[off + 0x88 + slot] = max(1, min(99, int(item["shirt_number"])))

    teams_path.write_bytes(bytes(t_buf))

    # 3. Patch teamnames.dat
    tn_records = parse_teamnames(teamnames_path)
    team_renames = patch.get("team_renames", [])
    for ren in team_renames:
        tidx = int(ren["team_idx"])
        if not (0 <= tidx < len(tn_records)):
            raise ValueError(f"Invalid team_idx {tidx} in team_renames")
        if "abbr" in ren:
            tn_records[tidx]["abbrs"] = [ren["abbr"]] * max(1, len(tn_records[tidx]["abbrs"]))
        if "short_name" in ren:
            tn_records[tidx]["shorts"] = [ren["short_name"]] * max(1, len(tn_records[tidx]["shorts"]))
        if "full_name" in ren:
            tn_records[tidx]["fulls"] = [ren["full_name"]] * max(1, len(tn_records[tidx]["fulls"]))

    if team_renames:
        teamnames_path.write_bytes(serialize_teamnames(tn_records))

    print(
        f"[inject_rosters] Applied {len(player_edits)} player edit(s), "
        f"{len(squad_updates)} squad update(s), and {len(team_renames)} team rename(s) "
        f"-> {target_data_dir}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Inject 2026/2027 roster edits into FIFA 11 NDS.")
    parser.add_argument("--patch", type=Path, default=DEFAULT_PATCH_JSON)
    parser.add_argument("--target", type=Path, default=DEFAULT_TARGET_DATA_DIR)
    args = parser.parse_args()
    inject_rosters(args.patch.resolve(), args.target.resolve())


if __name__ == "__main__":
    main()
