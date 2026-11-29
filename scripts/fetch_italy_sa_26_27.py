#!/usr/bin/env python3
"""
fetch_italy_sa_26_27.py - Fetches live 2026/27 Italian Serie A (20 clubs,
team_idx 186..205) official crests, official Serie A Enilive league logo (l31),
and strictly ordered 4-3-3 Starting XI + 5 Subs + Reserves squads from ESPN.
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
RED = (206, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 134, 64)
SKY = (102, 182, 238)
PUR = (98, 36, 148)
CLR = (134, 22, 46)
ORG = (238, 118, 18)

# 20 Serie A clubs (team_idx 186..205)
SERIE_A_CLUBS = [
    (186,   105, "ita.1", "ATA", "Atalanta", "Atalanta", 195, 83, 20, False, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, W, W))),
    (187,   107, "ita.1", "BOL", "Bologna", "Bologna", 193, 80, 20, False, (stripe_kit(RED, NVY, W, NVY), solid_kit(W, RED, NVY, W))),
    (188,  2572, "ita.1", "COM", "Como", "Como 1907", 199, 77, 20, False, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (189,  2925, "ita.1", "CAG", "Cagliari", "Cagliari", 200, 76, 20, False, (solid_kit(RED, NVY, NVY, NVY), solid_kit(W, RED, NVY, W))),
    (190,  4057, "ita.1", "FRO", "Frosinone", "Frosinone", 203, 74, 20, False, (solid_kit(YEL, BLU, YEL, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (191,  4007, "ita.1", "MON", "Monza", "AC Monza", 199, 75, 20, False, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, W, W))),
    (192,  3997, "ita.1", "SAS", "Sassuolo", "Sassuolo", 187, 76, 20, False, (stripe_kit(GRN, BK, BK, BK), solid_kit(W, GRN, W, W))),
    (193,   109, "ita.1", "FIO", "Fiorentina", "Fiorentina", 196, 80, 20, False, (solid_kit(PUR, W, PUR, PUR), solid_kit(W, PUR, W, W))),
    (194,  3263, "ita.1", "GEN", "Genoa", "Genoa", 199, 77, 20, False, (solid_kit(RED, NVY, NVY, NVY), solid_kit(W, RED, NVY, W))),
    (195,   110, "ita.1", "INT", "Inter", "Inter", 199, 86, 21, True, None),
    (196,   111, "ita.1", "JUV", "Juventus", "Juventus", 195, 84, 20, False, (stripe_kit(W, BK, BK, W), solid_kit(YEL, NVY, NVY, YEL))),
    (197,   112, "ita.1", "LAZ", "Lazio", "Lazio", 203, 81, 20, False, (solid_kit(SKY, W, W, W), solid_kit(NVY, SKY, NVY, NVY))),
    (198,   113, "ita.1", "LEC", "Lecce", "Lecce", 200, 75, 20, False, (stripe_kit(YEL, RED, RED, RED), solid_kit(W, RED, W, W))),
    (199,   103, "ita.1", "MIL", "AC Milan", "AC Milan", 195, 84, 20, False, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, W, W))),
    (200,   114, "ita.1", "NAP", "Napoli", "Napoli", 196, 84, 20, False, (solid_kit(SKY, W, W, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (201,   239, "ita.1", "TOR", "Torino", "Torino", 196, 78, 20, False, (solid_kit(CLR, W, W, CLR), solid_kit(W, CLR, CLR, W))),
    (202,   115, "ita.1", "PAR", "Parma", "Parma", 187, 76, 20, False, (solid_kit(W, BK, BK, W), solid_kit(YEL, BLU, BLU, YEL))),
    (203,   104, "ita.1", "ROM", "AS Roma", "AS Roma", 197, 82, 20, False, (solid_kit(CLR, YEL, CLR, CLR), solid_kit(W, CLR, W, W))),
    (204, 17530, "ita.1", "VEN", "Venezia", "Venezia", 205, 74, 20, False, (solid_kit(BK, ORG, BK, BK), solid_kit(W, GRN, W, W))),
    (205,   118, "ita.1", "UDI", "Udinese", "Udinese", 204, 77, 20, False, (stripe_kit(W, BK, BK, BK), solid_kit(YEL, BK, BK, YEL))),
]

ITA_LEAGUE_LOGOS = {
    "l31": "https://a.espncdn.com/i/leaguelogos/soccer/500/12.png",
}


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_italy_sa] Downloading {len(SERIE_A_CLUBS)} official Serie A crests + league logo...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(
                download_and_normalize_png,
                f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png",
                CREST_DIR / f"logo_{tidx:04d}.png",
                64,
            )
            for tidx, eid, *_ in SERIE_A_CLUBS
        ]
        for nm, url in ITA_LEAGUE_LOGOS.items():
            futs.append(ex.submit(download_and_normalize_png, url, LEAGUE_LOGO_DIR / f"{nm}.png", 64))
        for f in futs:
            f.result()
    print("[fetch_italy_sa] All 20 Serie A crests + Serie A league logo downloaded!")

    to_fetch = [c for c in SERIE_A_CLUBS if not c[9]]
    print(f"[fetch_italy_sa] Fetching live 2026/27 ESPN rosters for {len(to_fetch)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, use_top10, kits in to_fetch
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "italy_sa_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""italy_sa_data.py - Official 2026/2027 Italian Serie A (20 clubs, team_idx 186..205)."""',
        "",
        "from generate_top10_26_27 import SQUADS_26_27, KIT_SPECS",
        "",
        "SERIE_A_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, use_top10, kits in SERIE_A_CLUBS:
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
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[fetch_italy_sa] Wrote {out_path} ({len(SERIE_A_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
