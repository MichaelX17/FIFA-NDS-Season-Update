#!/usr/bin/env python3
"""
fetch_france_26_27.py - Fetches live 2026/27 French Ligue 1 (20 slots: 18 Ligue 1 +
AS Saint-Etienne & Stade de Reims, team_idx 110..129) and Ligue 2 (20 slots:
16 Ligue 2 + Amiens, Bordeaux, Caen, Valenciennes, team_idx 130..149) official crests,
official French league logos, and real 2026/27 squads from ESPN.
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
RED = (212, 20, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 134, 64)
ORG = (238, 118, 18)
SKY = (82, 174, 232)
PUR = (98, 42, 148)
CLR = (126, 22, 54)

# 20 Ligue 1 clubs (team_idx 110..129): keep PSG at 123, Monaco 112, Auxerre 111, Lille 118, Nice 120, Lyon 121, Marseille 122, Lens 124, Brest 125, Rennes 127, Toulouse 128!
FRA_L1_CLUBS = [
    (110, 7868, "fra.1", "ANG", "Angers", "Angers SCO", 140, 74, 20, False, (stripe_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (111,  172, "fra.1", "AUX", "Auxerre", "AJ Auxerre", 129, 75, 20, False, (solid_kit(W, BLU, W, W), solid_kit(BLU, W, BLU, BLU))),
    (112,  174, "fra.1", "ASM", "AS Monaco", "AS Monaco", 120, 82, 20, False, (solid_kit(RED, W, W, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (113, 3236, "fra.1", "HAC", "Le Havre", "Le Havre AC", 147, 74, 20, False, (solid_kit(NVY, SKY, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (114,  178, "fra.2", "STE", "St-Etienne", "AS St-Etienne", 121, 75, 20, False, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (115, 2697, "fra.1", "MNS", "Le Mans", "Le Mans FC", 110, 73, 20, False, (solid_kit(RED, YEL, RED, RED), solid_kit(W, RED, RED, W))),
    (116,  273, "fra.1", "FCL", "FC Lorient", "FC Lorient", 127, 75, 20, False, (solid_kit(ORG, BK, BK, ORG), solid_kit(W, ORG, BK, W))),
    (117, 6851, "fra.1", "PFC", "Paris FC", "Paris FC", 123, 75, 20, False, (solid_kit(NVY, SKY, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (118,  166, "fra.1", "LIL", "LOSC Lille", "LOSC Lille", 124, 81, 20, False, (solid_kit(RED, NVY, NVY, RED), solid_kit(W, RED, NVY, W))),
    (119,  180, "fra.1", "STR", "Strasbourg", "RC Strasbourg", 138, 78, 20, False, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (120, 2502, "fra.1", "OGC", "OGC Nice", "OGC Nice", 112, 79, 20, False, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, W, W))),
    (121,  167, "fra.1", "OL",  "Lyon", "Olympique Lyon", 114, 81, 20, False, (solid_kit(W, BLU, W, W), solid_kit(NVY, RED, NVY, NVY))),
    (122,  176, "fra.1", "OM",  "Marseille", "Ol. Marseille", 123, 82, 20, False, (solid_kit(W, SKY, W, W), solid_kit(NVY, SKY, NVY, NVY))),
    (123,  160, "fra.1", "PSG", "PSG", "Paris SG", 122, 87, 21, True, None),
    (124,  175, "fra.1", "RCL", "RC Lens", "RC Lens", 118, 80, 20, False, (stripe_kit(YEL, RED, BK, RED), solid_kit(BK, YEL, BK, BK))),
    (125, 6997, "fra.1", "SB",  "Brest", "Stade Brestois", 127, 77, 20, False, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (126, 3243, "fra.2", "SDR", "Reims", "Stade de Reims", 129, 76, 20, False, (solid_kit(RED, W, W, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (127,  169, "fra.1", "REN", "Rennes", "Stade Rennais", 140, 79, 20, False, (solid_kit(RED, BK, BK, RED), solid_kit(W, BK, BK, W))),
    (128,  179, "fra.1", "TFC", "Toulouse", "Toulouse FC", 147, 77, 20, False, (solid_kit(PUR, W, PUR, PUR), solid_kit(W, PUR, PUR, W))),
    (129,  170, "fra.1", "TRO", "Troyes", "ESTAC Troyes", 111, 74, 20, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
]

# 20 Ligue 2 clubs (team_idx 130..149)
FRA_L2_CLUBS = [
    (130, 3267, "fra.2", "ASN", "AS Nancy", "AS Nancy", 138, 71, 19, False, (solid_kit(W, RED, RED, W), solid_kit(RED, W, RED, RED))),
    (131,18066, "fra.2", "ANN", "Annecy", "FC Annecy", 136, 71, 19, False, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
    (132, 7869, "fra.2", "BOU", "Boulogne", "US Boulogne", 135, 70, 19, False, (stripe_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (133, 3171, "fra.2", "CLE", "Clermont", "Clermont Foot", 114, 71, 19, False, (solid_kit(CLR, BLU, BLU, CLR), solid_kit(W, CLR, CLR, W))),
    (134, 3170, "fra.2", "DIJ", "Dijon FCO", "Dijon FCO", 111, 71, 19, False, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, BK, W))),
    (135, 7732, "fra.2", "DUN", "Dunkerque", "USL Dunkerque", 132, 72, 19, False, (solid_kit(W, BLU, BLU, W), solid_kit(NVY, SKY, NVY, NVY))),
    (136, 6994, "fra.2", "GRE", "Grenoble", "Grenoble Foot", 131, 71, 19, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (137,  171, "fra.2", "EAG", "Guingamp", "EA Guingamp", 125, 72, 19, False, (solid_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (138,  177, "fra.2", "MET", "FC Metz", "FC Metz", 130, 74, 19, False, (solid_kit(CLR, W, CLR, CLR), solid_kit(W, CLR, CLR, W))),
    (139,  274, "fra.2", "MHS", "Montpellier", "Montpellier HSC", 122, 74, 19, False, (solid_kit(NVY, ORG, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (140,  165, "fra.2", "FCN", "FC Nantes", "FC Nantes", 127, 74, 19, False, (solid_kit(YEL, GRN, YEL, YEL), solid_kit(GRN, YEL, GRN, GRN))),
    (141,10678, "fra.2", "PAU", "Pau FC", "Pau FC", 147, 71, 19, False, (solid_kit(YEL, BLU, YEL, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (142,11884, "fra.2", "RED", "Red Star", "Red Star FC", 117, 71, 19, False, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (143, 7719, "fra.2", "ROD", "Rodez", "Rodez Aveyron", 128, 71, 19, False, (solid_kit(RED, YEL, RED, RED), solid_kit(W, RED, RED, W))),
    (144,  272, "fra.2", "SOC", "Sochaux", "FC Sochaux", 134, 71, 19, False, (solid_kit(YEL, NVY, NVY, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (145, 3266, "fra.2", "LAV", "Laval", "Stade Lavallois", 115, 71, 19, False, (solid_kit(ORG, BK, BK, ORG), solid_kit(W, ORG, BK, W))),
    (146, 3335, "fra.coupe_de_france", "AMI", "Amiens SC", "Amiens SC", 149, 71, 19, False, (solid_kit(W, BK, W, W), solid_kit(BK, W, BK, BK))),
    (147,  159, "fra.coupe_de_france", "BOR", "Bordeaux", "Gir. Bordeaux", 128, 72, 19, False, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (148, 2927, "fra.coupe_de_france", "SMC", "SM Caen", "SM Caen", 113, 71, 19, False, (stripe_kit(BLU, RED, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (149, 6732, "fra.coupe_de_france", "VA",  "Valenciennes", "Valenciennes FC", 124, 70, 19, False, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
]

FRA_LEAGUE_LOGOS = {
    "l16": "https://a.espncdn.com/i/leaguelogos/soccer/500/9.png",
    "frenchleaguelogo": "https://a.espncdn.com/i/leaguelogos/soccer/500/9.png",
    "l17": "https://a.espncdn.com/i/leaguelogos/soccer/500/96.png",
}


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    all_clubs = FRA_L1_CLUBS + FRA_L2_CLUBS
    print(f"[fetch_france] Downloading {len(all_clubs)} official club crests + {len(FRA_LEAGUE_LOGOS)} league logos...")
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
        for nm, url in FRA_LEAGUE_LOGOS.items():
            futs.append(ex.submit(download_and_normalize_png, url, LEAGUE_LOGO_DIR / f"{nm}.png", 64))
        for f in futs:
            f.result()
    print("[fetch_france] All 40 French crests + 3 league logos downloaded!")

    to_fetch = [c for c in all_clubs if not c[9]]
    print(f"[fetch_france] Fetching live 2026/27 ESPN rosters for {len(to_fetch)} clubs...")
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
        print(f"[fetch_france] Wrote {path} ({len(clubs)} clubs)")

    write_module(
        SCRIPTS_DIR / "france_l1_data.py",
        "LIGUE1_26_27",
        FRA_L1_CLUBS,
        "france_l1_data.py - Official 2026/2027 Ligue 1 (20 clubs, team_idx 110..129).",
    )
    write_module(
        SCRIPTS_DIR / "france_l2_data.py",
        "LIGUE2_26_27",
        FRA_L2_CLUBS,
        "france_l2_data.py - Official 2026/2027 Ligue 2 (20 clubs, team_idx 130..149).",
    )


if __name__ == "__main__":
    main()
