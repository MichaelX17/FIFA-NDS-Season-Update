#!/usr/bin/env python3
"""
parse_db.py - Reverse-engineered parser for FIFA 11 NDS databases:
  - DATA/players.dat    (12,286 x 64-byte fixed records)
  - DATA/teams.dat      (533 x 172-byte fixed records)
  - DATA/teamnames.dat  (533 variable-length multi-locale name records)

Exports full CSV reference tables and a clean 2026/2027 JSON override template
into data_26_27/.
"""

import argparse
import csv
import json
import struct
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = WORKSPACE_ROOT / "extracted" / "data" / "DATA"
DEFAULT_OUT_DIR = WORKSPACE_ROOT / "data_26_27"

PLAYER_RECORD_SIZE = 64
TEAM_RECORD_SIZE = 172
MAX_SQUAD_SIZE = 26

POS_CATEGORY_MAP = {0: "GK", 1: "DEF", 2: "MID", 3: "FWD"}
POS_CATEGORY_REV = {v: k for k, v in POS_CATEGORY_MAP.items()}

# 18 nibble-packed (0..15) attributes at offsets 0x34..0x3C (high nibble first, then low nibble)
STAT_NAMES = [
    "pace",            # 0x34 hi
    "acceleration",    # 0x34 lo
    "shot_power",      # 0x35 hi
    "finishing",       # 0x35 lo
    "long_shots",      # 0x36 hi
    "passing",         # 0x36 lo
    "crossing",        # 0x37 hi
    "dribbling",       # 0x37 lo
    "tackling",        # 0x38 hi
    "marking",         # 0x38 lo
    "strength",        # 0x39 hi
    "stamina",         # 0x39 lo
    "ball_control",    # 0x3A hi
    "agility",         # 0x3A lo
    "aggression",      # 0x3B hi
    "gk_diving",       # 0x3B lo
    "gk_handling",     # 0x3C hi
    "gk_reflexes",     # 0x3C lo
]


def unpack_nibbles(blob: bytes) -> dict[str, int]:
    """Unpack 9 bytes (0x34..0x3C) into 18 4-bit stats (0..15)."""
    vals = []
    for b in blob:
        vals.append((b >> 4) & 0x0F)
        vals.append(b & 0x0F)
    return dict(zip(STAT_NAMES, vals))


def pack_nibbles(stats: dict[str, int]) -> bytes:
    """Pack 18 4-bit stats (0..15) into 9 bytes."""
    vals = [max(0, min(15, int(stats[name]))) for name in STAT_NAMES]
    out = bytearray(9)
    for i in range(9):
        out[i] = ((vals[i * 2] & 0x0F) << 4) | (vals[i * 2 + 1] & 0x0F)
    return bytes(out)


def scale_99_to_15(rating_99: int) -> int:
    """Convert standard FIFA 1..99 attribute to FIFA 11 NDS 0..15 nibble scale."""
    r = max(1, min(99, int(rating_99)))
    return max(1, min(15, round((r - 20) / 5.5)))


def parse_players(path: Path) -> list[dict[str, Any]]:
    data = path.read_bytes()
    if len(data) % PLAYER_RECORD_SIZE != 0:
        raise ValueError(f"players.dat size {len(data)} is not a multiple of {PLAYER_RECORD_SIZE}")
    count = len(data) // PLAYER_RECORD_SIZE
    players = []
    for i in range(count):
        rec = data[i * PLAYER_RECORD_SIZE : (i + 1) * PLAYER_RECORD_SIZE]
        idx, face_id, ea_id = struct.unpack_from("<HHI", rec, 0)
        first_name = rec[8:25].split(b"\x00", 1)[0].decode("latin1")
        last_name = rec[25:42].split(b"\x00", 1)[0].decode("latin1")
        nationality = rec[0x2A]
        height_cm = rec[0x2E]
        pos_cat = rec[0x30]
        pos_primary = rec[0x31]
        pos_secondary = rec[0x32]
        shirt_byte = rec[0x33]
        left_footed = bool(shirt_byte & 0x80)
        shirt_number = shirt_byte & 0x7F
        stats = unpack_nibbles(rec[0x34:0x3D])

        players.append({
            "player_idx": idx,
            "ea_id": ea_id,
            "face_id": None if face_id == 0xFFFF else face_id,
            "first_name": first_name,
            "last_name": last_name,
            "nationality": nationality,
            "height_cm": height_cm,
            "pos_category": POS_CATEGORY_MAP.get(pos_cat, str(pos_cat)),
            "pos_primary": pos_primary,
            "pos_secondary": pos_secondary,
            "shirt_number": shirt_number,
            "preferred_foot": "L" if left_footed else "R",
            "stats": stats,
        })
    return players


def parse_teamnames(path: Path) -> list[dict[str, list[str]]]:
    data = path.read_bytes()
    pos = 0
    records = []
    while pos < len(data):
        c1 = data[pos]; pos += 1
        abbrs = [
            data[pos + k * 5 : pos + (k + 1) * 5].split(b"\x00", 1)[0].decode("latin1")
            for k in range(c1)
        ]
        pos += c1 * 5

        c2 = data[pos]; pos += 1
        shorts = [
            data[pos + k * 13 : pos + (k + 1) * 13].split(b"\x00", 1)[0].decode("latin1")
            for k in range(c2)
        ]
        pos += c2 * 13

        c3 = data[pos]; pos += 1
        fulls = [
            data[pos + k * 32 : pos + (k + 1) * 32].split(b"\x00", 1)[0].decode("latin1")
            for k in range(c3)
        ]
        pos += c3 * 32

        records.append({"abbrs": abbrs, "shorts": shorts, "fulls": fulls})
    return records


def parse_teams(teams_path: Path, teamnames_path: Path) -> list[dict[str, Any]]:
    t_data = teams_path.read_bytes()
    names = parse_teamnames(teamnames_path)
    if len(t_data) != len(names) * TEAM_RECORD_SIZE:
        raise ValueError(
            f"teams.dat size ({len(t_data)}) does not match {len(names)} x {TEAM_RECORD_SIZE}"
        )

    teams = []
    for i, nrec in enumerate(names):
        rec = t_data[i * TEAM_RECORD_SIZE : (i + 1) * TEAM_RECORD_SIZE]
        team_idx, flags, ea_team_id = struct.unpack_from("<HHI", rec, 0)
        rival_idx = struct.unpack_from("<H", rec, 0x1C)[0]
        squad_count = min(MAX_SQUAD_SIZE, rec[0x43])
        raw_slots = list(struct.unpack_from(f"<{MAX_SQUAD_SIZE}H", rec, 0x48))
        raw_numbers = list(rec[0x88 : 0x88 + MAX_SQUAD_SIZE])

        teams.append({
            "team_idx": team_idx,
            "ea_team_id": ea_team_id,
            "abbr": nrec["abbrs"][0] if nrec["abbrs"] else "",
            "short_name": nrec["shorts"][0] if nrec["shorts"] else "",
            "full_name": nrec["fulls"][0] if nrec["fulls"] else "",
            "all_abbrs": nrec["abbrs"],
            "all_shorts": nrec["shorts"],
            "all_fulls": nrec["fulls"],
            "rival_idx": rival_idx,
            "squad_count": squad_count,
            "player_indices": raw_slots[:squad_count],
            "shirt_numbers": raw_numbers[:squad_count],
        })
    return teams


def export_all(data_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    players = parse_players(data_dir / "players.dat")
    teams = parse_teams(data_dir / "teams.dat", data_dir / "teamnames.dat")

    # 1. Export teams_base.csv
    teams_csv = out_dir / "teams_base.csv"
    with teams_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "team_idx", "ea_team_id", "abbr", "short_name", "full_name",
            "rival_idx", "squad_count", "player_indices",
        ])
        for t in teams:
            writer.writerow([
                t["team_idx"], t["ea_team_id"], t["abbr"], t["short_name"],
                t["full_name"], t["rival_idx"], t["squad_count"],
                " ".join(str(x) for x in t["player_indices"]),
            ])

    # 2. Export players_base.csv
    players_csv = out_dir / "players_base.csv"
    with players_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "player_idx", "ea_id", "first_name", "last_name", "nationality",
            "height_cm", "pos_category", "shirt_number", "preferred_foot",
            *STAT_NAMES,
        ])
        for p in players:
            writer.writerow([
                p["player_idx"], p["ea_id"], p["first_name"], p["last_name"],
                p["nationality"], p["height_cm"], p["pos_category"],
                p["shirt_number"], p["preferred_foot"],
                *(p["stats"][k] for k in STAT_NAMES),
            ])

    # 3. Create clean 2026/2027 JSON override schema if not already present
    schema_json = out_dir / "rosters_26_27.json"
    if not schema_json.exists():
        template = {
            "_schema_notes": {
                "description": "FIFA 26 (2026/2027) Roster & Club Patch File for FIFA 11 NDS",
                "string_limits": {
                    "player_first_name": "Max 16 bytes (Latin-1, null-terminated in 17-byte buffer)",
                    "player_last_name": "Max 16 bytes (Latin-1, null-terminated in 17-byte buffer)",
                    "team_abbr": "Max 4 bytes (null-terminated in 5-byte buffer)",
                    "team_short_name": "Max 12 bytes (null-terminated in 13-byte buffer)",
                    "team_full_name": "Max 31 bytes (null-terminated in 32-byte buffer)",
                },
                "stats_scale": "Pass stats as 0..15 directly in 'stats', OR pass standard FIFA 1..99 values in 'stats_99' (auto-scaled to 0..15).",
                "reference_files": [
                    "data_26_27/teams_base.csv (find team_idx)",
                    "data_26_27/players_base.csv (find player_idx)",
                ],
            },
            "team_renames": [
                # Example:
                # {"team_idx": 66, "abbr": "ARS", "short_name": "Arsenal", "full_name": "Arsenal FC"}
            ],
            "player_edits": [
                # Example: overwrite an existing player_idx slot with a 2026/27 player
                # {
                #   "player_idx": 1645,
                #   "first_name": "Bukayo",
                #   "last_name": "Saka",
                #   "nationality": 14,
                #   "height_cm": 178,
                #   "pos_category": "FWD",
                #   "shirt_number": 7,
                #   "preferred_foot": "L",
                #   "stats_99": {
                #     "pace": 86, "acceleration": 88, "finishing": 85,
                #     "dribbling": 90, "passing": 85, "crossing": 86,
                #     "ball_control": 89, "stamina": 87
                #   }
                # }
            ],
            "squad_updates": [
                # Example: assign up to 26 player_idx values + shirt numbers to a team
                # {
                #   "team_idx": 66,
                #   "players": [
                #     {"player_idx": 1645, "shirt_number": 7}
                #   ]
                # }
            ],
        }
        schema_json.write_text(json.dumps(template, indent=2) + "\n", encoding="utf-8")

    print(f"[parse_db] Parsed {len(players):,} players and {len(teams):,} teams.")
    print(f"[parse_db] Exported:")
    print(f"  - {teams_csv}")
    print(f"  - {players_csv}")
    print(f"  - {schema_json}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse FIFA 11 NDS databases into CSV/JSON.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()
    export_all(args.data_dir.resolve(), args.out_dir.resolve())


if __name__ == "__main__":
    main()
