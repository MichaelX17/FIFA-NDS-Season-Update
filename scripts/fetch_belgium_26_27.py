#!/usr/bin/env python3
"""
fetch_belgium_26_27.py - Fetches live 2026/27 Belgian Pro League (16 clubs,
team_idx 12..27) official crests, official league logo (l4 if available),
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
GRN = (18, 134, 64)
PUR = (98, 36, 148)
CLR = (138, 22, 46)

# 16 Belgian Pro League clubs (team_idx 12..27)
BELGIUM_CLUBS = [
    (12,  3611, "bel.1", "GNT", "KAA Gent", "KAA Gent", 16, 77, 20, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (13,   441, "bel.1", "AND", "Anderlecht", "RSC Anderlecht", 16, 79, 20, (solid_kit(PUR, W, PUR, PUR), solid_kit(W, PUR, W, W))),
    (14,  3610, "bel.1", "CEB", "Cercle Brug", "Cercle Brugge", 16, 75, 19, (solid_kit(GRN, BK, BK, GRN), solid_kit(W, GRN, W, W))),
    (15,  3616, "bel.1", "CHA", "Charleroi", "Charleroi SC", 25, 75, 19, (stripe_kit(BK, W, BK, BK), solid_kit(W, BK, W, W))),
    (16,   570, "bel.1", "CLB", "Club Brugge", "Club Brugge", 13, 81, 20, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, W, W))),
    (17,  5807, "bel.1", "USG", "Union SG", "Union St-Gill.", 13, 80, 20, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (18, 17544, "bel.1", "ANT", "Antwerp", "Royal Antwerp", 16, 78, 20, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (19,  5786, "bel.1", "KOR", "Kortrijk", "KV Kortrijk", 27, 73, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (20,  7879, "bel.1", "KVM", "KV Mechelen", "KV Mechelen", 18, 75, 19, (stripe_kit(YEL, RED, BK, RED), solid_kit(W, RED, BK, W))),
    (21,  5579, "bel.1", "OHL", "OH Leuven", "OH Leuven", 20, 74, 19, (solid_kit(W, BK, W, W), solid_kit(BK, RED, BK, BK))),
    (22, 13450, "bel.1", "WAA", "Beveren", "SK Beveren", 12, 72, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (23,   938, "bel.1", "GNK", "KRC Genk", "KRC Genk", 24, 79, 20, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (24,   936, "bel.1", "STV", "Sint-Truid.", "Sint-Truidense", 23, 74, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (25,   559, "bel.1", "STA", "Standard", "Standard Liege", 13, 76, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (26,   606, "bel.1", "WES", "Westerlo", "KVC Westerlo", 23, 74, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (27,  4691, "bel.1", "ZWA", "Zulte-War.", "Zulte-Waregem", 19, 73, 19, (solid_kit(CLR, GRN, CLR, CLR), solid_kit(W, CLR, CLR, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_belgium] Downloading {len(BELGIUM_CLUBS)} official Belgian crests...")
    fallback_logo: dict[int, int] = {}

    def dl_crest(tidx: int, eid: int) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            fallback_logo[tidx] = tidx
            print(f"  [fallback] team {tidx} (ESPN {eid}) -> keeping original EA crest")

    def dl_league_logo() -> None:
        try:
            download_and_normalize_png("https://a.espncdn.com/i/leaguelogos/soccer/500/3901.png", LEAGUE_LOGO_DIR / "l4.png", 64)
        except Exception:
            pass  # Keep FIFA 11's Pro League logo if CDN doesn't host 3901

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(dl_crest, tidx, eid) for tidx, eid, *_ in BELGIUM_CLUBS]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_belgium] All 16 Belgian crests ready!")

    print(f"[fetch_belgium] Fetching live 2026/27 ESPN rosters for {len(BELGIUM_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in BELGIUM_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "belgium_pl_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""belgium_pl_data.py - Official 2026/2027 Belgian Pro League (16 clubs, team_idx 12..27)."""',
        "",
        "BELGIUM_PL_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in BELGIUM_CLUBS:
        lines.append(f"    {tidx}: {{  # ESPN {eid}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        if tidx in fallback_logo:
            lines.append(f'        "logo": ("keep", {tidx}),')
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
    print(f"[fetch_belgium] Wrote {out_path} ({len(BELGIUM_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
