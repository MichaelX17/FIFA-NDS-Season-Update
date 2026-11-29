#!/usr/bin/env python3
"""
fetch_turkey_26_27.py - Fetches live 2026/27 Turkish Super Lig (18 clubs,
team_idx 404..421) official crests and strictly ordered 4-3-3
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
RED = (212, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 134, 64)
ORG = (238, 118, 18)
SKY = (92, 174, 232)
CLR = (138, 22, 46)
PUR = (98, 36, 148)

# 18 Turkish Super Lig clubs (team_idx 404..421)
TURKEY_CLUBS = [
    (404,   7914, "tur.1", "IBFK", "Basaksehir", "Basaksehir FK", 406, 77, 20, (solid_kit(ORG, NVY, NVY, ORG), solid_kit(NVY, ORG, NVY, NVY))),
    (405,   9078, "tur.1", "ALA",  "Alanyaspor", "Alanyaspor", 416, 74, 19, (solid_kit(ORG, GRN, ORG, ORG), solid_kit(W, ORG, W, W))),
    (406,   1895, "tur.1", "BJK",  "Besiktas", "Besiktas JK", 411, 80, 20, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (407, 132335, "tur.1", "AME",  "Amed SFK", "Amed SFK", 412, 72, 19, (stripe_kit(GRN, RED, BK, GRN), solid_kit(W, GRN, W, W))),
    (408,   7656, "tur.1", "RIZ",  "Rizespor", "Caykur Rizespor", 421, 74, 19, (stripe_kit(BLU, GRN, BLU, BLU), solid_kit(W, GRN, W, W))),
    (409,  19267, "tur.1", "ERZ",  "Erzurumspor", "Erzurumspor FK", 421, 72, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (410,    436, "tur.1", "FEN",  "Fenerbahce", "Fenerbahce SK", 411, 82, 20, (stripe_kit(YEL, NVY, W, NVY), solid_kit(NVY, YEL, NVY, NVY))),
    (411,    432, "tur.1", "GAL",  "Galatasaray", "Galatasaray SK", 410, 83, 20, (solid_kit(RED, YEL, W, RED), solid_kit(W, RED, W, W))),
    (412,  20070, "tur.1", "GFK",  "Gaziantep", "Gaziantep FK", 407, 74, 19, (stripe_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (413,    996, "tur.1", "GEN",  "Genclerb.", "Genclerbirligi", 417, 73, 19, (stripe_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (414,  20729, "tur.1", "EYU",  "Eyupspor", "Eyupspor", 415, 74, 19, (solid_kit(PUR, YEL, PUR, PUR), solid_kit(W, PUR, W, W))),
    (415,   6870, "tur.1", "KAS",  "Kasimpasa", "Kasimpasa SK", 414, 74, 19, (stripe_kit(BLU, W, BLU, BLU), solid_kit(NVY, W, NVY, NVY))),
    (416,    789, "tur.1", "GOZ",  "Goztepe", "Goztepe SK", 405, 76, 19, (solid_kit(YEL, RED, RED, YEL), solid_kit(W, RED, W, W))),
    (417,   7648, "tur.1", "KON",  "Konyaspor", "Konyaspor", 413, 74, 19, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (418,    995, "tur.1", "KOC",  "Kocaelispor", "Kocaelispor", 406, 73, 19, (stripe_kit(GRN, BK, BK, GRN), solid_kit(W, GRN, BK, W))),
    (419,  11429, "tur.1", "SAM",  "Samsunspor", "Samsunspor", 421, 76, 20, (solid_kit(RED, W, W, RED), solid_kit(BK, RED, BK, BK))),
    (420, 132334, "tur.1", "COR",  "Corum FK", "Corum FK", 419, 72, 19, (stripe_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (421,    997, "tur.1", "TS",   "Trabzonspor", "Trabzonspor", 410, 79, 20, (stripe_kit(CLR, SKY, CLR, CLR), solid_kit(W, CLR, W, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_turkey] Downloading {len(TURKEY_CLUBS)} official Turkish crests...")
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
            download_and_normalize_png("https://a.espncdn.com/i/leaguelogos/soccer/500/3946.png", LEAGUE_LOGO_DIR / "l68.png", 64)
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(dl_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in TURKEY_CLUBS
        ]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_turkey] All 18 Turkish crests ready!")

    print(f"[fetch_turkey] Fetching live 2026/27 ESPN rosters for {len(TURKEY_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in TURKEY_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "turkey_sl_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""turkey_sl_data.py - Official 2026/2027 Turkish Super Lig (18 clubs, team_idx 404..421)."""',
        "",
        "TURKEY_SL_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in TURKEY_CLUBS:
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
    print(f"[fetch_turkey] Wrote {out_path} ({len(TURKEY_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
