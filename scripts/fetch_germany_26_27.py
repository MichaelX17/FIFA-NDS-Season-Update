#!/usr/bin/env python3
"""
fetch_germany_26_27.py - Fetches live 2026/27 German Bundesliga (18 clubs,
team_idx 150..167) and 2. Bundesliga (18 clubs, team_idx 168..185) official crests,
official Bundesliga / 2. Bundesliga league logos, and strictly ordered 4-3-3
Starting XI + 5 Subs + Reserves squads from ESPN.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_england_26_27 import (
    CREST_DIR,
    LEAGUE_LOGO_DIR,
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
RED = (214, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (248, 210, 20)
GRN = (18, 134, 64)
BRN = (98, 62, 36)
SKY = (92, 174, 232)

# 18 Bundesliga clubs (team_idx 150..167):
# Keep Bayern 156, Dortmund 157, M'gladbach 158, Frankfurt 159, Schalke 160,
# Leverkusen 155, Hoffenheim 154, Mainz 153, Koln 151, HSV 162, Freiburg 164,
# Stuttgart 165, Werder Bremen 167!
GER_BL1_CLUBS = [
    (150,   598, "ger.1", "FCU", "Union Berlin", "1. FC Union Berlin", 177, 77, 20, False, (solid_kit(RED, W, W, RED), solid_kit(BK, RED, BK, BK))),
    (151,   122, "ger.1", "KOE", "1. FC Koln", "1. FC Koln", 158, 77, 20, False, (solid_kit(W, RED, W, W), solid_kit(RED, W, RED, RED))),
    (152,  3841, "ger.1", "FCA", "FC Augsburg", "FC Augsburg", 156, 77, 20, False, (solid_kit(W, RED, W, W), solid_kit(GRN, W, GRN, GRN))),
    (153,  2950, "ger.1", "M05", "Mainz 05", "1. FSV Mainz 05", 159, 78, 20, False, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (154,  7911, "ger.1", "TSG", "Hoffenheim", "TSG Hoffenheim", 165, 78, 20, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (155,   131, "ger.1", "B04", "Leverkusen", "Bay. Leverkusen", 151, 84, 20, False, (solid_kit(BK, RED, BK, BK), solid_kit(W, RED, RED, W))),
    (156,   132, "ger.1", "BAY", "Bayern", "Bayern Munchen", 157, 88, 19, True, None),
    (157,   124, "ger.1", "BVB", "Dortmund", "Bor. Dortmund", 160, 84, 20, False, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (158,   268, "ger.1", "BMG", "M'gladbach", "Bor. M'gladbach", 151, 78, 20, False, (solid_kit(W, BK, W, W), solid_kit(GRN, W, GRN, GRN))),
    (159,   125, "ger.1", "SGE", "Frankfurt", "Eint. Frankfurt", 153, 81, 20, False, (stripe_kit(RED, BK, BK, BK), solid_kit(W, BK, BK, W))),
    (160,   133, "ger.1", "S04", "Schalke 04", "FC Schalke 04", 157, 77, 20, False, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (161, 11420, "ger.1", "RBL", "RB Leipzig", "RB Leipzig", 156, 83, 20, False, (solid_kit(W, RED, RED, W), solid_kit(NVY, RED, NVY, NVY))),
    (162,   127, "ger.1", "HSV", "Hamburg", "Hamburger SV", 167, 77, 20, False, (solid_kit(W, BLU, RED, BLU), solid_kit(NVY, SKY, NVY, NVY))),
    (163,  3307, "ger.1", "SCP", "Paderborn", "SC Paderborn 07", 170, 75, 20, False, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, BK, W))),
    (164,   126, "ger.1", "SCF", "SC Freiburg", "SC Freiburg", 165, 80, 20, False, (solid_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (165,   134, "ger.1", "VFB", "Stuttgart", "VfB Stuttgart", 164, 81, 20, False, (solid_kit(W, RED, W, W), solid_kit(RED, W, RED, RED))),
    (166, 10388, "ger.1", "ELV", "Elversberg", "SV Elversberg", 173, 74, 20, False, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (167,   137, "ger.1", "SVW", "Werder", "Werder Bremen", 162, 79, 20, False, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
]

# 18 2. Bundesliga clubs (team_idx 168..185)
GER_BL2_CLUBS = [
    (168,  6418, "ger.2", "HDH", "Heidenheim", "1. FC Heidenheim", 165, 74, 19, False, (solid_kit(RED, BLU, RED, RED), solid_kit(W, RED, BLU, W))),
    (169, 10382, "ger.2", "FCM", "Magdeburg", "1. FC Magdeburg", 174, 73, 19, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (170,  2506, "ger.2", "DSC", "Bielefeld", "Arm. Bielefeld", 163, 72, 19, False, (solid_kit(BLU, BK, BK, BLU), solid_kit(W, BLU, BK, W))),
    (171,   123, "ger.2", "COT", "Cottbus", "Energie Cottbus", 174, 71, 19, False, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (172,   269, "ger.2", "FCN", "Nurnberg", "1. FC Nurnberg", 182, 73, 19, False, (solid_kit((148, 22, 42), BK, BK, (148, 22, 42)), solid_kit(W, (148, 22, 42), BK, W))),
    (173,   130, "ger.2", "FCK", "K'lautern", "1. FC K'lautern", 178, 74, 19, False, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
    (174,  7017, "ger.2", "SGD", "Dresden", "Dynamo Dresden", 169, 72, 19, False, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (175,  2428, "ger.2", "H96", "Hannover 96", "Hannover 96", 183, 74, 19, False, (solid_kit(RED, BK, BK, RED), solid_kit(W, GRN, BK, W))),
    (176,  7884, "ger.2", "KSV", "Kiel", "Holstein Kiel", 162, 74, 19, False, (solid_kit(BLU, W, W, RED), solid_kit(W, BLU, BLU, W))),
    (177,   129, "ger.2", "BSC", "Hertha BSC", "Hertha BSC", 150, 74, 19, False, (stripe_kit(BLU, W, BLU, BLU), solid_kit(NVY, W, NVY, NVY))),
    (178,  4471, "ger.2", "KSC", "Karlsruhe", "Karlsruher SC", 173, 73, 19, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (179,  3812, "ger.2", "SVD", "Darmstadt", "SV Darmstadt 98", 159, 73, 19, False, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (180,   270, "ger.2", "STP", "St. Pauli", "FC St. Pauli", 162, 75, 19, False, (solid_kit(BRN, W, BRN, BRN), solid_kit(W, BRN, BRN, W))),
    (181,   138, "ger.2", "WOB", "Wolfsburg", "VfL Wolfsburg", 175, 76, 19, False, (solid_kit((68, 178, 42), W, (68, 178, 42), (68, 178, 42)), solid_kit(NVY, (68, 178, 42), NVY, NVY))),
    (182,  3070, "ger.2", "SGF", "Greuther", "Greuther Furth", 172, 72, 19, False, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (183,  3067, "ger.2", "EBS", "Braunschweig", "E. Braunschweig", 175, 72, 19, False, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (184,   121, "ger.2", "BOC", "VfL Bochum", "VfL Bochum", 160, 74, 19, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (185,  7013, "ger.2", "OSN", "Osnabruck", "VfL Osnabruck", 170, 71, 19, False, (solid_kit((112, 42, 168), W, W, (112, 42, 168)), solid_kit(W, (112, 42, 168), (112, 42, 168), W))),
]

GER_LEAGUE_LOGOS = {
    "l19": "https://a.espncdn.com/i/leaguelogos/soccer/500/10.png",
    "l20": "https://a.espncdn.com/i/leaguelogos/soccer/500/11.png",
}


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    all_clubs = GER_BL1_CLUBS + GER_BL2_CLUBS
    print(f"[fetch_germany] Downloading {len(all_clubs)} official club crests + {len(GER_LEAGUE_LOGOS)} league logos...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(
                download_and_normalize_png,
                f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png",
                CREST_DIR / f"logo_{tidx:04d}.png",
                64,
            )
            for tidx, eid, *_ in all_clubs
        ]
        for nm, url in GER_LEAGUE_LOGOS.items():
            futs.append(ex.submit(download_and_normalize_png, url, LEAGUE_LOGO_DIR / f"{nm}.png", 64))
        for f in futs:
            f.result()
    print("[fetch_germany] All 36 German crests + 2 league logos downloaded!")

    to_fetch = [c for c in all_clubs if not c[9]]
    print(f"[fetch_germany] Fetching live 2026/27 ESPN rosters for {len(to_fetch)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, use_top10, kits in to_fetch
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    def write_module(path: Path, var_name: str, clubs: list, header_doc: str) -> None:
        lines = [
            "#!/usr/bin/env python3",
            f'"""{header_doc}"""',
            "",
            "from generate_top10_26_27 import SQUADS_26_27, KIT_SPECS",
            "",
            f"{var_name}: dict[int, dict] = {{",
        ]
        for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, use_top10, kits in clubs:
            lines.append(f"    {tidx}: {{  # ESPN {eid}")
            lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
            lines.append(f'        "logo": ("official", {tidx}),')
            if use_top10:
                lines.append(f'        "kits": KIT_SPECS[{tidx}],')
                lines.append(f'        "players": SQUADS_26_27[{tidx}]["players"],')
            else:
                lines.append(f'        "kits": {kits!r},')
                lines.append('        "players": [')
                for pl in rosters[tidx]:
                    lines.append(f"            {pl!r},")
                lines.append("        ],")
            lines.append("    },")
        lines.append("}")
        lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[fetch_germany] Wrote {path} ({len(clubs)} clubs)")

    write_module(
        SCRIPTS_DIR / "germany_bl1_data.py",
        "BUNDESLIGA_26_27",
        GER_BL1_CLUBS,
        "germany_bl1_data.py - Official 2026/2027 Bundesliga (18 clubs, team_idx 150..167).",
    )
    write_module(
        SCRIPTS_DIR / "germany_bl2_data.py",
        "BUNDESLIGA2_26_27",
        GER_BL2_CLUBS,
        "germany_bl2_data.py - Official 2026/2027 2. Bundesliga (18 clubs, team_idx 168..185).",
    )


if __name__ == "__main__":
    main()
