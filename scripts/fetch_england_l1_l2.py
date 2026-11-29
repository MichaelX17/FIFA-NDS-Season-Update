#!/usr/bin/env python3
"""
fetch_england_l1_l2.py - Fetches live 2026/27 EFL League One (24 clubs, 330..353,
including Leicester City) and EFL League Two (24 clubs, 354..377) official crests
and real 2026/27 squads from ESPN, generating:
  - data_26_27/gfx_custom/official_crests/logo_{tidx:04d}.png (48 club crests)
  - scripts/england_l1_data.py                                (24 League One clubs)
  - scripts/england_l2_data.py                                (24 League Two clubs)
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

# Helper kit presets
def solid_kit(c1, c2, shorts=None, socks=None):
    return ("solid", c1, c2, c1, c2, shorts or c2, socks or c1)

def stripe_kit(c1, c2, shorts=None, socks=None):
    return ("stripes", c1, c2, c1, c2, shorts or (18, 18, 22), socks or c1)

W = (248, 248, 248)
BK = (18, 18, 22)
RED = (212, 20, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 128, 62)
ORG = (238, 118, 18)
SKY = (96, 176, 234)
CLR = (126, 22, 54)

# 24 EFL League One clubs (team_idx 330..353)
L1_CLUBS = [
    (330, 3802, "eng.3", "WIM", "Wimbledon", "AFC Wimbledon", 343, 68, 18, (solid_kit(BLU, YEL, BLU, BLU), solid_kit(YEL, BLU, BLU, YEL))),
    (331,  397, "eng.3", "BAR", "Barnsley", "Barnsley", 349, 70, 18, (solid_kit(RED, W, W, RED), solid_kit(W, RED, BK, W))),
    (332,  346, "eng.3", "BLP", "Blackpool", "Blackpool", 103, 70, 18, (solid_kit(ORG, W, W, ORG), solid_kit(W, ORG, BK, W))),
    (333,  387, "eng.3", "BRD", "Bradford", "Bradford City", 338, 69, 18, (stripe_kit(CLR, YEL, BK, CLR), solid_kit(W, CLR, CLR, W))),
    (334, 3129, "eng.3", "BRO", "Bromley", "Bromley", 340, 68, 18, (solid_kit(W, BK, BK, W), solid_kit(YEL, BK, BK, YEL))),
    (335, 2567, "eng.3", "BRT", "Burton", "Burton Albion", 342, 68, 18, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (336,  351, "eng.3", "CAM", "Cambridge", "Cambridge Utd", 346, 68, 18, (solid_kit(YEL, BK, BK, YEL), solid_kit(W, BK, BK, W))),
    (337,  279, "eng.3", "DON", "Doncaster", "Doncaster", 331, 69, 18, (stripe_kit(RED, W, W, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (338,  335, "eng.3", "HUD", "Huddersfield", "Huddersfield", 333, 71, 18, (stripe_kit(BLU, W, W, BLU), solid_kit(BK, YEL, BK, BK))),
    (339,  375, "eng.3", "LEI", "Leicester", "Leicester City", 85, 74, 20, (solid_kit(BLU, W, W, BLU), solid_kit(BK, YEL, BK, BK))),
    (340,  309, "eng.3", "LEY", "Leyton Orient", "Leyton Orient", 334, 69, 18, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
    (341,  301, "eng.3", "LTN", "Luton", "Luton Town", 97, 73, 20, (solid_kit(ORG, NVY, NVY, ORG), solid_kit(W, ORG, NVY, W))),
    (342,  304, "eng.3", "MNF", "Mansfield", "Mansfield Town", 344, 69, 18, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (343,  390, "eng.3", "MKD", "MK Dons", "MK Dons", 330, 69, 18, (solid_kit(W, BK, W, W), solid_kit(BK, YEL, BK, BK))),
    (344,  340, "eng.3", "NCO", "Notts County", "Notts County", 85, 69, 18, (stripe_kit(BK, W, BK, BK), solid_kit(BLU, W, BLU, BLU))),
    (345,  311, "eng.3", "OXF", "Oxford Utd", "Oxford United", 348, 72, 20, (solid_kit(YEL, NVY, NVY, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (346,  342, "eng.3", "PET", "Peterborough", "Peterborough", 336, 70, 18, (solid_kit(BLU, W, W, BLU), solid_kit(BK, YEL, BK, BK))),
    (347,  307, "eng.3", "PLY", "Plymouth", "Plymouth Argyle", 362, 72, 20, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (348,  338, "eng.3", "REA", "Reading", "Reading", 345, 71, 20, (stripe_kit(BLU, W, BLU, BLU), solid_kit(YEL, BLU, BLU, YEL))),
    (349,  399, "eng.3", "SHW", "Sheff. Wed", "Sheffield Wed", 107, 72, 20, (stripe_kit(BLU, W, BK, BLU), solid_kit(YEL, NVY, NVY, YEL))),
    (350,  285, "eng.3", "STE", "Stevenage", "Stevenage", 341, 69, 18, (stripe_kit(RED, W, RED, RED), solid_kit(NVY, W, NVY, NVY))),
    (351,  400, "eng.3", "STO", "Stockport", "Stockport", 352, 71, 18, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (352,  350, "eng.3", "WIG", "Wigan", "Wigan Athletic", 88, 70, 18, (stripe_kit(BLU, W, BLU, BLU), solid_kit(BK, RED, BK, BK))),
    (353,  344, "eng.3", "WYC", "Wycombe", "Wycombe", 345, 70, 18, (solid_kit(NVY, SKY, NVY, NVY), solid_kit(W, NVY, NVY, W))),
]

# 24 EFL League Two clubs (team_idx 354..377)
L2_CLUBS = [
    (354, 2731, "eng.4", "ACC", "Accrington", "Accrington", 90, 65, 18, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, BK, W))),
    (355,  280, "eng.4", "BRN", "Barnet", "Barnet", 360, 65, 18, (stripe_kit(ORG, BK, BK, ORG), solid_kit(W, BK, BK, W))),
    (356,  308, "eng.4", "BRI", "Bristol Rvrs", "Bristol Rovers", 89, 67, 18, (stripe_kit(BLU, W, W, BLU), solid_kit(BK, YEL, BK, BK))),
    (357,  320, "eng.4", "CHL", "Cheltenham", "Cheltenham", 356, 66, 18, (stripe_kit(RED, W, BK, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (358,  343, "eng.4", "CHE", "Chesterfield", "Chesterfield", 342, 67, 18, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (359,  339, "eng.4", "COL", "Colchester", "Colchester", 83, 66, 18, (stripe_kit(BLU, W, W, BLU), solid_kit(YEL, BLU, BLU, YEL))),
    (360, 2594, "eng.4", "CRA", "Crawley", "Crawley Town", 364, 66, 18, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, BK, W))),
    (361,  396, "eng.4", "CRE", "Crewe", "Crewe Alexandra", 369, 66, 18, (solid_kit(RED, W, W, RED), solid_kit(NVY, W, NVY, NVY))),
    (362,  324, "eng.4", "EXE", "Exeter", "Exeter City", 347, 67, 18, (stripe_kit(RED, W, BK, RED), solid_kit(W, BK, BK, W))),
    (363, 3891, "eng.4", "FLE", "Fleetwood", "Fleetwood Town", 332, 66, 18, (solid_kit(RED, W, W, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (364,  389, "eng.4", "GIL", "Gillingham", "Gillingham", 360, 66, 18, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (365,  386, "eng.4", "GRI", "Grimsby", "Grimsby Town", 94, 66, 18, (stripe_kit(BK, W, BK, RED), solid_kit(RED, BK, BK, RED))),
    (366,  635, "eng.4", "NWP", "Newport", "Newport County", 91, 65, 18, (solid_kit(YEL, BK, BK, YEL), solid_kit(W, BK, BK, W))),
    (367,  353, "eng.4", "NHT", "Northampton", "Northampton", 346, 67, 18, (solid_kit(CLR, W, W, CLR), solid_kit(W, CLR, CLR, W))),
    (368,  332, "eng.4", "OLD", "Oldham", "Oldham Athletic", 370, 66, 18, (solid_kit(BLU, W, W, BLU), solid_kit(ORG, NVY, NVY, ORG))),
    (369,  348, "eng.4", "PTV", "Port Vale", "Port Vale", 106, 67, 18, (solid_kit(W, BK, BK, W), solid_kit(BK, YEL, BK, BK))),
    (370,  303, "eng.4", "RCH", "Rochdale", "Rochdale", 368, 65, 18, (stripe_kit(BLU, BK, BK, BLU), solid_kit(W, BLU, BLU, W))),
    (371,  402, "eng.4", "ROT", "Rotherham", "Rotherham Utd", 331, 68, 18, (solid_kit(RED, W, W, RED), solid_kit(BK, YEL, BK, BK))),
    (372, 4703, "eng.4", "SAL", "Salford", "Salford City", 368, 66, 18, (solid_kit(RED, W, W, BK), solid_kit(W, BK, BK, W))),
    (373,  302, "eng.4", "SHR", "Shrewsbury", "Shrewsbury", 376, 66, 18, (stripe_kit(BLU, YEL, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (374,  341, "eng.4", "SWI", "Swindon", "Swindon Town", 345, 66, 18, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (375,  345, "eng.4", "TRN", "Tranmere", "Tranmere Rovers", 73, 66, 18, (solid_kit(W, BLU, W, W), solid_kit(NVY, GRN, NVY, NVY))),
    (376,  401, "eng.4", "WAL", "Walsall", "Walsall", 373, 67, 18, (solid_kit(RED, W, W, RED), solid_kit(W, GRN, BK, W))),
    (377,  315, "eng.4", "YRK", "York City", "York City", 365, 65, 18, (solid_kit(RED, NVY, NVY, RED), solid_kit(W, NVY, NVY, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    all_clubs = L1_CLUBS + L2_CLUBS

    print(f"[fetch_l1_l2] Downloading {len(all_clubs)} official League One & Two crests...")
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
        for f in futs:
            f.result()
    print("[fetch_l1_l2] All 48 crests downloaded!")

    print(f"[fetch_l1_l2] Fetching live 2026/27 ESPN rosters for {len(all_clubs)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in all_clubs
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    def write_module(path: Path, var_name: str, clubs: list, header_doc: str) -> None:
        lines = [
            "#!/usr/bin/env python3",
            f'"""{header_doc}"""',
            "",
            f"{var_name}: dict[int, dict] = {{",
        ]
        for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in clubs:
            lines.append(f"    {tidx}: {{  # ESPN {eid}")
            lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
            lines.append(f'        "logo": ("official", {tidx}),')
            lines.append(f'        "kits": {kits!r},')
            lines.append('        "players": [')
            for pl in rosters[tidx]:
                lines.append(f"            {pl!r},")
            lines.append("        ],")
            lines.append("    },")
        lines.append("}")
        lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[fetch_l1_l2] Wrote {path} ({len(clubs)} clubs)")

    write_module(
        SCRIPTS_DIR / "england_l1_data.py",
        "LEAGUE_ONE_26_27",
        L1_CLUBS,
        "england_l1_data.py - Official 2026/2027 EFL League One (24 clubs, team_idx 330..353).",
    )
    write_module(
        SCRIPTS_DIR / "england_l2_data.py",
        "LEAGUE_TWO_26_27",
        L2_CLUBS,
        "england_l2_data.py - Official 2026/2027 EFL League Two (24 clubs, team_idx 354..377).",
    )


if __name__ == "__main__":
    main()
