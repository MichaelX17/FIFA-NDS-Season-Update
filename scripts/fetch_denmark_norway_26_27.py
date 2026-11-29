#!/usr/bin/env python3
"""
fetch_denmark_norway_26_27.py - Fetches live 2026/27 Danish Superliga (12 clubs,
team_idx 0..11) and 2026 Norwegian Eliteserien (16 clubs, team_idx 244..259)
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
ORG = (238, 118, 18)
SKY = (82, 174, 232)

# 12 Danish Superliga clubs (team_idx 0..11)
DENMARK_CLUBS = [
    ( 0,  3585, "den.1", "ACH", "AC Horsens", "AC Horsens", 1, 70, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    ( 1,  7853, "den.1", "AGF", "AGF Aarhus", "AGF Aarhus", 8, 74, 19, (solid_kit(W, NVY, NVY, W), solid_kit(NVY, W, NVY, NVY))),
    ( 2,   575, "den.1", "BIF", "Brondby IF", "Brondby IF", 3, 76, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    ( 3,   909, "den.1", "FCK", "Kobenhavn", "F.C. Kobenhavn", 2, 79, 20, (solid_kit(W, BLU, W, W), solid_kit(NVY, W, NVY, NVY))),
    ( 4,   572, "den.1", "FCM", "Midtjylland", "FC Midtjylland", 11, 78, 20, (solid_kit(BK, RED, BK, BK), solid_kit(W, RED, W, W))),
    ( 5,  3101, "den.1", "FCN", "Nordsjaell.", "FC Nordsjaelland", 6, 75, 19, (solid_kit(RED, YEL, RED, RED), solid_kit(YEL, RED, YEL, YEL))),
    ( 6,  7860, "den.1", "LBK", "Lyngby BK", "Lyngby BK", 5, 71, 19, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    ( 7, 11550, "den.1", "OB",  "Odense BK", "Odense BK", 2, 72, 19, (stripe_kit(BLU, W, BLU, BLU), solid_kit(BK, BLU, BK, BK))),
    ( 8,  3132, "den.1", "RFC", "Randers FC", "Randers FC", 1, 73, 19, (solid_kit(SKY, NVY, NVY, SKY), solid_kit(BK, SKY, BK, BK))),
    ( 9,   607, "den.1", "SIF", "Silkeborg", "Silkeborg IF", 11, 73, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (10,  8118, "den.1", "SJE", "Sonderjyske", "Sonderjyske", 7, 71, 19, (solid_kit(SKY, W, W, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (11,  3153, "den.1", "VFF", "Viborg FF", "Viborg FF", 4, 73, 19, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
]

# 16 Norwegian Eliteserien clubs (team_idx 244..259)
NORWAY_CLUBS = [
    (244,  3278, "nor.1", "AAL", "Aalesund", "Aalesunds FK", 252, 70, 19, (solid_kit(ORG, BLU, BLU, ORG), solid_kit(BLU, ORG, BLU, BLU))),
    (245,  2980, "nor.1", "BG",  "Bodo/Glimt", "FK Bodo/Glimt", 257, 79, 20, (solid_kit(YEL, BK, YEL, YEL), solid_kit(BK, YEL, BK, BK))),
    (246,  3039, "nor.1", "FFK", "Fredrikstad", "Fredrikstad FK", 256, 72, 19, (solid_kit(W, RED, RED, W), solid_kit(RED, W, RED, RED))),
    (247, 21380, "nor.1", "HAM", "HamKam", "HamKam", 251, 70, 19, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (248,  6750, "nor.1", "IKS", "IK Start", "IK Start", 258, 70, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (249, 22165, "nor.1", "KFU", "KFUM Oslo", "KFUM Oslo", 259, 71, 19, (solid_kit(RED, W, BLU, RED), solid_kit(W, RED, W, W))),
    (250,  6672, "nor.1", "KBK", "Kristians.", "Kristiansund BK", 252, 71, 19, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (251,   987, "nor.1", "LSK", "Lillestrom", "Lillestrom SK", 259, 73, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (252,  2715, "nor.1", "MOL", "Molde FK", "Molde FK", 253, 76, 19, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (253,   438, "nor.1", "RBK", "Rosenborg", "Rosenborg BK", 252, 75, 19, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (254,   620, "nor.1", "BRA", "SK Brann", "SK Brann", 258, 76, 19, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
    (255,  3279, "nor.1", "SAN", "Sandefjord", "Sandefjord", 246, 71, 19, (solid_kit(BLU, RED, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (256,  5002, "nor.1", "S08", "Sarpsborg", "Sarpsborg 08", 246, 72, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (257,  5270, "nor.1", "TIL", "Tromso IL", "Tromso IL", 245, 73, 19, (stripe_kit(RED, W, W, RED), solid_kit(NVY, RED, NVY, NVY))),
    (258,   510, "nor.1", "VIK", "Viking FK", "Viking FK", 254, 76, 19, (solid_kit(NVY, W, W, NVY), solid_kit(W, NVY, NVY, W))),
    (259,  2791, "nor.1", "VIF", "Valerenga", "Valerenga", 251, 73, 19, (solid_kit(BLU, RED, W, BLU), solid_kit(W, BLU, BLU, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    all_clubs = DENMARK_CLUBS + NORWAY_CLUBS
    fallback_custom: dict[int, tuple] = {}

    def dl_crest(tidx: int, eid: int, abbr: str, home_kit: tuple) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            fallback_custom[tidx] = ("stripes", home_kit[1], home_kit[2], YEL, abbr[:3])
            print(f"  [fallback] team {tidx} (ESPN {eid}) -> custom shield")

    print(f"[fetch_den_nor] Downloading {len(all_clubs)} official crests...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(dl_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in all_clubs
        ]
        for f in futs:
            f.result()
    print("[fetch_den_nor] All 28 crests ready!")

    print(f"[fetch_den_nor] Fetching live ESPN rosters for {len(all_clubs)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in all_clubs
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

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
        print(f"[fetch_den_nor] Wrote {path} ({len(clubs)} clubs)")

    write_mod(SCRIPTS_DIR / "denmark_sl_data.py", "DENMARK_SL_26_27", DENMARK_CLUBS,
              "denmark_sl_data.py - Official 2026/2027 Danish Superliga (12 clubs, team_idx 0..11).")
    write_mod(SCRIPTS_DIR / "norway_el_data.py", "NORWAY_EL_26_27", NORWAY_CLUBS,
              "norway_el_data.py - Official 2026 Norwegian Eliteserien (16 clubs, team_idx 244..259).")


if __name__ == "__main__":
    main()
