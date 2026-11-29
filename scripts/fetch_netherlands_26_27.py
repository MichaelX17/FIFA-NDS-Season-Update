#!/usr/bin/env python3
"""
fetch_netherlands_26_27.py - Fetches live 2026/27 Dutch Eredivisie (18 clubs,
team_idx 48..65) official crests, official Eredivisie league logo (l10),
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

# 18 Eredivisie clubs (team_idx 48..65)
EREDIVISIE_CLUBS = [
    (48, 2726, "ned.1", "ADO", "ADO Den Haag", "ADO Den Haag", 56, 72, 19, (stripe_kit(YEL, GRN, GRN, YEL), solid_kit(BK, YEL, BK, BK))),
    (49,  140, "ned.1", "AZ",  "AZ Alkmaar", "AZ Alkmaar", 50, 79, 20, (solid_kit(RED, W, W, W), solid_kit(NVY, RED, NVY, NVY))),
    (50,  139, "ned.1", "AJA", "Ajax", "Ajax", 56, 82, 20, (("hechter", W, RED, W, RED, W, W), solid_kit(NVY, YEL, NVY, NVY))),
    (51,  143, "ned.1", "FOR", "Fortuna", "Fortuna Sittard", 60, 73, 19, (solid_kit(YEL, GRN, GRN, YEL), solid_kit(GRN, YEL, GRN, GRN))),
    (52, 2566, "ned.1", "EXC", "Excelsior", "SBV Excelsior", 56, 72, 19, (solid_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (53,  145, "ned.1", "GRO", "Groningen", "FC Groningen", 62, 74, 19, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (54,  152, "ned.1", "TWE", "FC Twente", "FC Twente", 57, 79, 20, (solid_kit(RED, W, RED, RED), solid_kit(NVY, RED, NVY, NVY))),
    (55,  153, "ned.1", "UTR", "FC Utrecht", "FC Utrecht", 50, 78, 20, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, W, W))),
    (56,  142, "ned.1", "FEY", "Feyenoord", "Feyenoord", 50, 82, 20, (solid_kit(RED, W, BK, BK), solid_kit(NVY, GRN, NVY, NVY))),
    (57, 3706, "ned.1", "GAE", "Go Ahead", "Go Ahead Eagles", 58, 75, 19, (solid_kit(RED, YEL, RED, RED), solid_kit(W, RED, RED, W))),
    (58, 2565, "ned.1", "PEC", "PEC Zwolle", "PEC Zwolle", 57, 73, 19, (stripe_kit(BLU, W, W, BLU), solid_kit(BK, BLU, BK, BK))),
    (59,  147, "ned.1", "NEC", "N.E.C.", "NEC Nijmegen", 60, 76, 19, (solid_kit(RED, GRN, BK, BK), solid_kit(W, RED, BK, W))),
    (60,  148, "ned.1", "PSV", "PSV", "PSV Eindhoven", 50, 83, 20, (stripe_kit(RED, W, BK, W), solid_kit(NVY, (82, 184, 236), NVY, NVY))),
    (61, 3736, "ned.1", "CAM", "Cambuur", "SC Cambuur", 62, 72, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (62,  146, "ned.1", "HEE", "Heerenveen", "sc Heerenveen", 53, 75, 19, (stripe_kit(BLU, W, W, BK), solid_kit(BK, BLU, BK, BK))),
    (63,  151, "ned.1", "SPA", "Sparta", "Sparta R'dam", 56, 74, 19, (stripe_kit(RED, W, BK, BK), solid_kit(BK, RED, BK, BK))),
    (64, 3735, "ned.1", "TEL", "Telstar", "SC Telstar", 49, 71, 19, (solid_kit(W, BLU, W, W), solid_kit(BLU, W, BLU, BLU))),
    (65,  156, "ned.1", "WIL", "Willem II", "Willem II", 60, 73, 19, (stripe_kit(RED, W, W, BLU), solid_kit(NVY, RED, NVY, NVY))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_netherlands] Downloading {len(EREDIVISIE_CLUBS)} official Eredivisie crests + league logo...")

    def dl_league_logo() -> None:
        for url in (
            "https://a.espncdn.com/i/leaguelogos/soccer/500/725.png",
            "https://a.espncdn.com/i/leaguelogos/soccer/500/11.png",
        ):
            try:
                download_and_normalize_png(url, LEAGUE_LOGO_DIR / "l10.png", 64)
                return
            except Exception:
                continue

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [
            ex.submit(
                download_and_normalize_png,
                f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png",
                CREST_DIR / f"logo_{tidx:04d}.png",
                64,
            )
            for tidx, eid, *_ in EREDIVISIE_CLUBS
        ]
        futs.append(ex.submit(dl_league_logo))
        for f in futs:
            f.result()
    print("[fetch_netherlands] All 18 Eredivisie crests + league logo ready!")

    print(f"[fetch_netherlands] Fetching live 2026/27 ESPN rosters for {len(EREDIVISIE_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in EREDIVISIE_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "netherlands_ed_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""netherlands_ed_data.py - Official 2026/2027 Dutch Eredivisie (18 clubs, team_idx 48..65)."""',
        "",
        "EREDIVISIE_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in EREDIVISIE_CLUBS:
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
    print(f"[fetch_netherlands] Wrote {out_path} ({len(EREDIVISIE_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
