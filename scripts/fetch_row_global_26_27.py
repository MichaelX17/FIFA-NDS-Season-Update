#!/usr/bin/env python3
"""
fetch_row_global_26_27.py - Fetches live 2026/27 Global Giants Rest of World
(8 clubs: Benfica, Boca Juniors, FC Porto, Olympiacos, Sporting CP, Al-Nassr,
Al-Hilal, River Plate, team_idx 422..429) official crests and strictly ordered
4-3-3 Starting XI + 5 Subs + Reserves squads from ESPN.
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

# 8 Global Giants in Rest of World (team_idx 422..429)
ROW_CLUBS = [
    (422, 1929, "por.1", "SLB", "SL Benfica", "SL Benfica", 424, 82, 20, (solid_kit(RED, W, W, RED), solid_kit(BK, RED, BK, BK))),
    (423,    5, "arg.1", "BOC", "Boca Jrs", "Boca Juniors", 429, 79, 20, (solid_kit(NVY, YEL, NVY, NVY), solid_kit(YEL, NVY, YEL, YEL))),
    (424,  437, "por.1", "FCP", "FC Porto", "FC Porto", 422, 82, 20, (stripe_kit(BLU, W, BLU, W), solid_kit(NVY, YEL, NVY, NVY))),
    (425,  435, "gre.1", "OLY", "Olympiacos", "Olympiacos CFP", 422, 79, 20, (stripe_kit(RED, W, W, RED), solid_kit(NVY, RED, NVY, NVY))),
    (426, 2250, "por.1", "SCP", "Sporting CP", "Sporting CP", 422, 83, 20, (stripe_kit(GRN, W, BK, GRN), solid_kit(BK, GRN, BK, BK))),
    (427,  817, "ksa.1", "NSR", "Al-Nassr", "Al-Nassr FC", 428, 82, 20, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (428,  929, "ksa.1", "HIL", "Al-Hilal", "Al-Hilal SFC", 427, 83, 20, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (429,   16, "arg.1", "RIV", "River Plate", "River Plate", 423, 80, 20, (solid_kit(W, RED, BK, W), solid_kit(RED, W, RED, RED))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[fetch_row] Downloading {len(ROW_CLUBS)} official Global Giants crests + live 2026/27 rosters...")
    with ThreadPoolExecutor(max_workers=8) as ex:
        crest_futs = [
            ex.submit(
                download_and_normalize_png,
                f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png",
                CREST_DIR / f"logo_{tidx:04d}.png",
                64,
            )
            for tidx, eid, *_ in ROW_CLUBS
        ]
        roster_futs = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in ROW_CLUBS
        }
        for f in crest_futs:
            f.result()
        rosters = {tidx: fut.result() for fut, tidx in roster_futs.items()}

    out_path = SCRIPTS_DIR / "row_global_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""row_global_data.py - Official 2026/2027 Global Giants Rest of World (8 clubs, team_idx 422..429)."""',
        "",
        "ROW_GLOBAL_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in ROW_CLUBS:
        lines.append(f"    {tidx}: {{  # ESPN {eid}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        lines.append(f'        "logo": ("official", {tidx}),')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in rosters[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[fetch_row] Wrote {out_path} ({len(ROW_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
