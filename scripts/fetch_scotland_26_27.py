#!/usr/bin/env python3
"""
fetch_scotland_26_27.py - Fetches live 2026/27 Scottish Premiership (12 clubs,
team_idx 260..271) official crests, official league logo (l50 if available),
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
ORG = (238, 118, 18)
CLR = (128, 22, 48)

# 12 Scottish Premiership clubs (team_idx 260..271)
SCOTLAND_CLUBS = [
    (260, 263, "sco.1", "ABE", "Aberdeen", "Aberdeen", 268, 74, 19, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, W, W))),
    (261, 256, "sco.1", "CEL", "Celtic", "Celtic", 268, 80, 20, (stripe_kit(GRN, W, W, W), solid_kit(BK, GRN, BK, BK))),
    (262, 264, "sco.1", "DUN", "Dundee Utd", "Dundee United", 263, 72, 19, (solid_kit(ORG, BK, BK, ORG), solid_kit(W, ORG, BK, W))),
    (263, 261, "sco.1", "DFC", "Dundee FC", "Dundee FC", 262, 71, 19, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (264, 262, "sco.1", "HOM", "Hearts", "Heart of Midl.", 265, 75, 19, (solid_kit(CLR, W, W, CLR), solid_kit(W, CLR, CLR, W))),
    (265, 258, "sco.1", "HIB", "Hibernian", "Hibernian", 264, 74, 19, (solid_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (266, 254, "sco.1", "FAL", "Falkirk", "Falkirk FC", 264, 70, 19, (solid_kit(NVY, W, W, NVY), solid_kit(W, NVY, NVY, W))),
    (267, 260, "sco.1", "KIL", "Kilmarnock", "Kilmarnock", 271, 72, 19, (stripe_kit(BLU, W, BLU, BLU), solid_kit(YEL, BLU, BLU, YEL))),
    (268, 257, "sco.1", "RAN", "Rangers", "Rangers", 261, 80, 20, (solid_kit(BLU, W, W, BK), solid_kit(W, BLU, BLU, W))),
    (269, 266, "sco.1", "MOT", "Motherwell", "Motherwell", 267, 72, 19, (solid_kit(YEL, CLR, CLR, YEL), solid_kit(CLR, YEL, CLR, CLR))),
    (270, 267, "sco.1", "STJ", "St Johnstone", "St Johnstone", 262, 71, 19, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (271, 250, "sco.1", "STM", "St Mirren", "St Mirren", 267, 73, 19, (stripe_kit(BK, W, BK, W), solid_kit(RED, BK, BK, RED))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_scotland] Downloading {len(SCOTLAND_CLUBS)} official Scottish crests + league logo...")

    def dl_league_logo() -> None:
        try:
            download_and_normalize_png("https://a.espncdn.com/i/leaguelogos/soccer/500/735.png", LEAGUE_LOGO_DIR / "l50.png", 64)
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
            for tidx, eid, *_ in SCOTLAND_CLUBS
        ]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_scotland] All 12 Scottish crests + league logo ready!")

    print(f"[fetch_scotland] Fetching live 2026/27 ESPN rosters for {len(SCOTLAND_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SCOTLAND_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "scotland_pl_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""scotland_pl_data.py - Official 2026/2027 Scottish Premiership (12 clubs, team_idx 260..271)."""',
        "",
        "SCOTLAND_PL_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SCOTLAND_CLUBS:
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
    print(f"[fetch_scotland] Wrote {out_path} ({len(SCOTLAND_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
