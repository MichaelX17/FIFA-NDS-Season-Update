#!/usr/bin/env python3
"""
fetch_mls_26_27.py - Fetches live 2026 Major League Soccer (16 flagship clubs,
team_idx 228..243) official crests, official MLS league logo (l39),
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
SKY = (102, 182, 238)
PNK = (242, 148, 178)
PUR = (98, 36, 148)
ORG = (238, 118, 18)
GLD = (218, 178, 52)

# 16 flagship 2026 MLS clubs (team_idx 228..243)
MLS_CLUBS = [
    (228,   182, "usa.1", "CHI",  "Chicago Fire", "Chicago Fire FC", 230, 74, 19, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, W, W))),
    (229, 20232, "usa.1", "MIA",  "Inter Miami", "Inter Miami CF", 237, 80, 20, (solid_kit(PNK, BK, PNK, PNK), solid_kit(BK, PNK, BK, BK))),
    (230,   183, "usa.1", "CLB",  "Columbus", "Columbus Crew", 231, 78, 20, (solid_kit(YEL, BK, YEL, YEL), solid_kit(BK, YEL, BK, BK))),
    (231, 18267, "usa.1", "CIN",  "Cincinnati", "FC Cincinnati", 230, 78, 20, (solid_kit(BLU, ORG, BLU, BLU), solid_kit(W, ORG, W, W))),
    (232, 18418, "usa.1", "ATL",  "Atlanta Utd", "Atlanta United", 237, 76, 19, (stripe_kit(RED, BK, BK, BK), solid_kit(W, GLD, W, W))),
    (233, 18966, "usa.1", "LAFC", "LAFC", "Los Angeles FC", 235, 79, 20, (solid_kit(BK, GLD, BK, BK), solid_kit(W, GLD, W, W))),
    (234, 22529, "usa.1", "SD",   "San Diego FC", "San Diego FC", 235, 76, 19, (solid_kit(NVY, SKY, NVY, NVY), solid_kit(W, NVY, W, W))),
    (235,   187, "usa.1", "LA",   "LA Galaxy", "LA Galaxy", 233, 78, 20, (solid_kit(W, NVY, W, W), solid_kit(NVY, GLD, NVY, NVY))),
    (236, 17606, "usa.1", "NYC",  "NYCFC", "New York City", 238, 77, 20, (solid_kit(SKY, NVY, W, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (237, 12011, "usa.1", "ORL",  "Orlando City", "Orlando City SC", 229, 77, 19, (solid_kit(PUR, GLD, PUR, PUR), solid_kit(W, PUR, W, W))),
    (238,   190, "usa.1", "RBNY", "NY Red Bulls", "Red Bull NY", 236, 76, 19, (solid_kit(W, RED, RED, W), solid_kit(RED, W, RED, RED))),
    (239, 10739, "usa.1", "PHI",  "Philadelphia", "Phila. Union", 238, 77, 19, (solid_kit(NVY, GLD, NVY, NVY), solid_kit(W, NVY, W, W))),
    (240,  9723, "usa.1", "POR",  "Portland", "Portland Timbers", 241, 76, 19, (solid_kit(GRN, GLD, GRN, GRN), solid_kit(W, GRN, W, W))),
    (241,  9726, "usa.1", "SEA",  "Seattle", "Seattle Sounders", 240, 78, 20, (solid_kit((94, 188, 46), NVY, NVY, (94, 188, 46)), solid_kit(NVY, (94, 188, 46), NVY, NVY))),
    (242,  9727, "usa.1", "VAN",  "Vancouver", "Vancouver WC", 243, 76, 19, (solid_kit(W, NVY, W, W), solid_kit(NVY, SKY, NVY, NVY))),
    (243,  7318, "usa.1", "TOR",  "Toronto FC", "Toronto FC", 242, 75, 20, (solid_kit(RED, BK, RED, RED), solid_kit(W, RED, W, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_mls] Downloading {len(MLS_CLUBS)} official MLS crests + league logo...")

    def dl_league_logo() -> None:
        try:
            download_and_normalize_png("https://a.espncdn.com/i/leaguelogos/soccer/500/770.png", LEAGUE_LOGO_DIR / "l39.png", 64)
        except Exception:
            pass

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(
                download_and_normalize_png,
                f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png",
                CREST_DIR / f"logo_{tidx:04d}.png",
                64,
            )
            for tidx, eid, *_ in MLS_CLUBS
        ]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_mls] All 16 MLS crests + league logo ready!")

    print(f"[fetch_mls] Fetching live 2026 ESPN rosters for {len(MLS_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in MLS_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "mls_26_27_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""mls_26_27_data.py - Official 2026 Major League Soccer (16 clubs, team_idx 228..243)."""',
        "",
        "MLS_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in MLS_CLUBS:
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
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[fetch_mls] Wrote {out_path} ({len(MLS_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
