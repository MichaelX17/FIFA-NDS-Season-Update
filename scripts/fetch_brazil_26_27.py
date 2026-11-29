#!/usr/bin/env python3
"""
fetch_brazil_26_27.py - Fetches live 2026 Brazilian Serie A (20 clubs,
team_idx 28..47) official crests, official league logo (l7 if available),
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
RED = (212, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 128, 62)
SKY = (82, 174, 232)
CLR = (134, 22, 46)

# 20 Brazilian Serie A clubs (team_idx 28..47)
BRAZIL_CLUBS = [
    (28, 3458, "bra.1", "CAP", "Athletico-PR", "Athletico-PR", 34, 77, 20, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (29, 7632, "bra.1", "CAM", "Atletico-MG", "Atletico-MG", 35, 79, 20, (stripe_kit(BK, W, BK, W), solid_kit(W, BK, W, W))),
    (30, 9967, "bra.1", "BAH", "EC Bahia", "EC Bahia", 47, 77, 20, (solid_kit(W, BLU, BLU, RED), solid_kit(BLU, RED, BLU, BLU))),
    (31, 6086, "bra.1", "BOT", "Botafogo", "Botafogo", 36, 80, 20, (stripe_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (32, 9318, "bra.1", "CHA", "Chapecoense", "Chapecoense", 34, 73, 20, (solid_kit(GRN, W, GRN, GRN), solid_kit(W, GRN, W, W))),
    (33,  874, "bra.1", "COR", "Corinthians", "Corinthians", 41, 79, 20, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (34, 3456, "bra.1", "CFC", "Coritiba", "Coritiba", 28, 74, 20, (solid_kit(W, GRN, BK, W), solid_kit(GRN, W, GRN, GRN))),
    (35, 2022, "bra.1", "CRU", "Cruzeiro", "Cruzeiro", 29, 79, 20, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (36,  819, "bra.1", "FLA", "Flamengo", "Flamengo", 37, 82, 20, (stripe_kit(RED, BK, W, RED), solid_kit(W, RED, BK, W))),
    (37, 3445, "bra.1", "FLU", "Fluminense", "Fluminense", 36, 78, 20, (stripe_kit(CLR, GRN, W, W), solid_kit(W, CLR, CLR, W))),
    (38, 6273, "bra.1", "GRE", "Gremio", "Gremio", 39, 78, 20, (stripe_kit(SKY, BK, BK, W), solid_kit(W, SKY, W, W))),
    (39, 1936, "bra.1", "INT", "Internacion.", "Internacional", 38, 79, 20, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (40, 9169, "bra.1", "MIR", "Mirassol", "Mirassol FC", 42, 74, 20, (solid_kit(YEL, GRN, YEL, YEL), solid_kit(W, GRN, W, W))),
    (41, 2029, "bra.1", "PAL", "Palmeiras", "Palmeiras", 33, 82, 20, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (42, 6079, "bra.1", "RBB", "Bragantino", "RB Bragantino", 40, 76, 20, (solid_kit(W, RED, RED, W), solid_kit(NVY, RED, NVY, NVY))),
    (43, 4936, "bra.1", "REM", "Clube Remo", "Clube do Remo", 30, 72, 20, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, W, W))),
    (44, 2674, "bra.1", "SAN", "Santos FC", "Santos FC", 45, 78, 20, (solid_kit(W, BK, W, W), solid_kit(BK, W, BK, BK))),
    (45, 2026, "bra.1", "SAO", "Sao Paulo", "Sao Paulo FC", 33, 79, 20, (solid_kit(W, RED, W, W), stripe_kit(RED, BK, BK, BK))),
    (46, 3454, "bra.1", "VAS", "Vasco", "Vasco da Gama", 36, 77, 20, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (47, 3457, "bra.1", "VIT", "EC Vitoria", "EC Vitoria", 30, 75, 20, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_brazil] Downloading {len(BRAZIL_CLUBS)} official Brazilian crests...")
    fallback_custom: dict[int, tuple] = {}

    def dl_crest(tidx: int, eid: int, abbr: str, home_kit: tuple) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            fallback_custom[tidx] = ("stripes", home_kit[1], home_kit[2], YEL, abbr[:3])
            print(f"  [fallback] team {tidx} (ESPN {eid}) -> custom shield")

    def dl_league_logo() -> None:
        try:
            download_and_normalize_png("https://a.espncdn.com/i/leaguelogos/soccer/500/630.png", LEAGUE_LOGO_DIR / "l7.png", 64)
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(dl_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in BRAZIL_CLUBS
        ]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_brazil] All 20 Brazilian crests ready!")

    print(f"[fetch_brazil] Fetching live 2026 ESPN rosters for {len(BRAZIL_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in BRAZIL_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "brazil_sa_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""brazil_sa_data.py - Official 2026 Brazilian Serie A (20 clubs, team_idx 28..47)."""',
        "",
        "BRAZIL_SA_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in BRAZIL_CLUBS:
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
    lines.append("}")
    lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[fetch_brazil] Wrote {out_path} ({len(BRAZIL_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
