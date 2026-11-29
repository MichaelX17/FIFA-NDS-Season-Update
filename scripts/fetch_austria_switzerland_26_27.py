#!/usr/bin/env python3
"""
fetch_austria_switzerland_26_27.py - Fetches live 2026/27 Austrian Bundesliga
(10 clubs, team_idx 469..478) and Swiss Super League (10 clubs, team_idx 494..503)
official crests and strictly ordered 4-3-3 Starting XI + 5 Subs + Reserves squads.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_england_26_27 import (
    CREST_DIR,
    SCRIPTS_DIR,
    download_and_normalize_png,
    fetch_espn_roster,
)

def solid_kit(c1, c2, shorts=None, socks=None):
    return ("solid", c1, c2, c1, c2, shorts or c2, socks or c1)

def stripe_kit(c1, c2, shorts=None, socks=None):
    return ("stripes", c1, c2, c1, c2, shorts or (18, 18, 22), socks or c1)

W = (248, 248, 248)
BK = (18, 18, 22)
RED = (212, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 134, 64)
PUR = (98, 36, 148)
CLR = (138, 22, 46)

# 10 Austrian Bundesliga clubs (team_idx 469..478)
AUSTRIA_CLUBS = [
    (469,  1382, "aut.1", "FAK", "Austria Wien", "FK Austria Wien", 471, 75, 19, (solid_kit(PUR, W, PUR, PUR), solid_kit(W, PUR, W, W))),
    (470,  4411, "aut.1", "LAS", "LASK Linz", "LASK Linz", 472, 76, 19, (stripe_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (471,   519, "aut.1", "RAP", "Rapid Wien", "SK Rapid Wien", 469, 76, 19, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (472,  2790, "aut.1", "RBS", "RB Salzburg", "RB Salzburg", 477, 80, 19, (solid_kit(W, RED, RED, W), solid_kit(NVY, RED, NVY, NVY))),
    (473, 13294, "aut.1", "WAC", "Wolfsberger", "Wolfsberger AC", 477, 74, 19, (solid_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (474,  6907, "aut.1", "HAR", "TSV Hartberg", "TSV Hartberg", 477, 72, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (475, 21846, "aut.1", "GAK", "Grazer AK", "Grazer AK", 477, 71, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (476,  3759, "aut.1", "RIE", "SV Ried", "SV Ried", 470, 71, 19, (solid_kit(GRN, BK, BK, GRN), solid_kit(W, GRN, W, W))),
    (477,  3746, "aut.1", "STU", "Sturm Graz", "SK Sturm Graz", 475, 79, 19, (solid_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (478,  4405, "aut.1", "ALT", "SCR Altach", "SC Altach", 472, 71, 19, (solid_kit(W, BK, BK, W), solid_kit(BK, YEL, BK, BK))),
]

# 10 Swiss Super League clubs (team_idx 494..503)
SWITZERLAND_CLUBS = [
    (494,  7672, "sui.1", "LUG", "FC Lugano", "FC Lugano", 496, 76, 19, (solid_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (495,  2722, "sui.1", "YB",  "Young Boys", "BSC Young Boys", 496, 79, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (496,   989, "sui.1", "FCB", "FC Basel", "FC Basel", 501, 79, 19, (solid_kit(RED, BLU, BLU, RED), solid_kit(W, RED, BLU, W))),
    (497,  7640, "sui.1", "FCL", "FC Luzern", "FC Luzern", 501, 74, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (498,  3076, "sui.1", "SIO", "FC Sion", "FC Sion", 500, 73, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (499,   557, "sui.1", "STG", "St. Gallen", "FC St. Gallen", 501, 75, 19, (solid_kit(GRN, W, GRN, GRN), solid_kit(W, GRN, W, W))),
    (500, 20032, "sui.1", "SER", "Servette FC", "Servette FC", 503, 76, 19, (solid_kit(CLR, W, CLR, CLR), solid_kit(W, CLR, W, W))),
    (501,  3019, "sui.1", "FCZ", "FC Zurich", "FC Zurich", 502, 76, 19, (solid_kit(W, BLU, W, W), solid_kit(BLU, W, BLU, BLU))),
    (502,   492, "sui.1", "GCZ", "Grasshopper", "Grasshoppers", 501, 73, 19, (solid_kit(BLU, W, W, BLU), solid_kit(BK, BLU, BK, BK))),
    (503, 11551, "sui.1", "LAU", "Lausanne", "FC Lausanne", 500, 74, 19, (solid_kit(W, BLU, W, W), solid_kit(BLU, W, BLU, BLU))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    all_clubs = AUSTRIA_CLUBS + SWITZERLAND_CLUBS
    fallback_custom: dict[int, tuple] = {}

    def dl_crest(tidx: int, eid: int, abbr: str, home_kit: tuple) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            fallback_custom[tidx] = ("stripes", home_kit[1], home_kit[2], YEL, abbr[:3])
            print(f"  [fallback] team {tidx} (ESPN {eid}) -> custom shield")

    print(f"[fetch_aut_sui] Downloading {len(all_clubs)} official crests + fetching live ESPN rosters...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        crest_futs = [
            ex.submit(dl_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in all_clubs
        ]
        roster_futs = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in all_clubs
        }
        for f in crest_futs:
            f.result()
        rosters = {tidx: fut.result() for fut, tidx in roster_futs.items()}

    def write_mod(path: Path, var_name: str, clubs: list, doc: str) -> None:
        lines = ["#!/usr/bin/env python3", f'"""{doc}"""', "", f"{var_name}: dict[int, dict] = {{"]
        for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in clubs:
            lines.append(f"    {tidx}: {{  # ESPN {eid}")
            lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
            if tidx in fallback_custom:
                lines.append(f'        "logo": ("custom", {fallback_custom[tidx]!r}),')
            else:
                lines.append(f'        "logo": ("official", {tidx}),')
            lines.append(f'        "kits": {kits!r},')
            lines.append('        "players": [')
            for pl in rosters[tidx]:
                lines.append(f"            {pl!r},")
            lines.append("        ],")
            lines.append("    },")
        lines.extend(["}", ""])
        path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[fetch_aut_sui] Wrote {path} ({len(clubs)} clubs)")

    write_mod(SCRIPTS_DIR / "austria_bl_data.py", "AUSTRIA_BL_26_27", AUSTRIA_CLUBS,
              "austria_bl_data.py - Official 2026/2027 Austrian Bundesliga (10 clubs, team_idx 469..478).")
    write_mod(SCRIPTS_DIR / "switzerland_sl_data.py", "SWITZERLAND_SL_26_27", SWITZERLAND_CLUBS,
              "switzerland_sl_data.py - Official 2026/2027 Swiss Super League (10 clubs, team_idx 494..503).")


if __name__ == "__main__":
    main()
