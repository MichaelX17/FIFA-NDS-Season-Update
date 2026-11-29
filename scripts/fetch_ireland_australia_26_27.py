#!/usr/bin/env python3
"""
fetch_ireland_australia_26_27.py - Fetches live 2026/27 Australian A-League Men
(11 clubs, team_idx 520..530) from ESPN and 2026 League of Ireland Premier Division
(10 clubs, team_idx 378..387) from Wikipedia {{fs player}} templates, generating
strictly ordered 4-3-3 Starting XI + 5 Subs + Reserves squads.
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
from fetch_czech_korea_26_27 import fetch_wiki_roster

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
PUR = (98, 36, 148)
CLR = (138, 22, 46)

# 10 League of Ireland Premier Division clubs (team_idx 378..387)
IRELAND_CLUBS = [
    (378, "Bohemian_F.C.",             ("keep", 378), "BOH", "Bohemians", "Bohemians FC", 383, 70, 19, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (379, "Derry_City_F.C.",           ("custom", ("stripes", RED, W, BK, "DER")), "DER", "Derry City", "Derry City FC", 384, 71, 19, (stripe_kit(RED, W, BK, RED), solid_kit(BK, RED, BK, BK))),
    (380, "Drogheda_United_F.C.",      ("keep", 380), "DRO", "Drogheda", "Drogheda Utd.", 381, 69, 19, (solid_kit(CLR, SKY, W, CLR), solid_kit(W, CLR, CLR, W))),
    (381, "Dundalk_F.C.",              ("keep", 381), "DUN", "Dundalk FC", "Dundalk FC", 380, 69, 19, (solid_kit(W, BK, BK, W), solid_kit(BK, RED, BK, BK))),
    (382, "Galway_United_F.C.",        ("keep", 382), "GAL", "Galway Utd", "Galway United", 384, 69, 19, (solid_kit(CLR, W, CLR, CLR), solid_kit(W, CLR, CLR, W))),
    (383, "Shamrock_Rovers_F.C.",      ("keep", 383), "SHA", "Shamrock", "Shamrock Rovers", 378, 72, 19, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (384, "Sligo_Rovers_F.C.",         ("keep", 384), "SLI", "Sligo Rvrs", "Sligo Rovers", 379, 69, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (385, "Shelbourne_F.C.",           ("custom", ("solid", RED, W, YEL, "SHL")), "SHL", "Shelbourne", "Shelbourne FC", 378, 71, 19, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, RED, W))),
    (386, "St_Patrick's_Athletic_F.C.",("keep", 386), "STP", "St. Pat's", "St. Patrick's", 383, 71, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (387, "Waterford_F.C.",            ("custom", ("solid", BLU, W, YEL, "WAT")), "WAT", "Waterford", "Waterford FC", 382, 69, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
]

# 11 Australian A-League Men clubs (team_idx 520..530)
AUSTRALIA_CLUBS = [
    (520,  5321, "aus.1", "ADL", "Adelaide", "Adelaide United", 524, 72, 18, (solid_kit(RED, NVY, RED, RED), solid_kit(W, RED, W, W))),
    (521,  5326, "aus.1", "BRI", "Brisbane", "Brisbane Roar", 529, 71, 18, (solid_kit(ORG, BK, BK, ORG), solid_kit(W, ORG, BK, W))),
    (522,  5325, "aus.1", "CCM", "C. Coast", "Central Coast", 526, 72, 18, (solid_kit(YEL, NVY, NVY, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (523, 22344, "aus.1", "AUC", "Auckland FC", "Auckland FC", 530, 73, 18, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, BK, W))),
    (524,  5328, "aus.1", "MVC", "Melb. Vict.", "Melb. Victory", 525, 74, 18, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (525, 11143, "aus.1", "MCY", "Melb. City", "Melbourne City", 524, 74, 18, (solid_kit(SKY, W, W, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (526,  5323, "aus.1", "NEW", "Newc. Jets", "Newcastle Jets", 522, 71, 18, (solid_kit(BLU, RED, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (527, 13696, "aus.1", "WSW", "W. Sydney", "W. Sydney Wand.", 529, 73, 18, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (528,  5322, "aus.1", "PER", "Perth Glory", "Perth Glory", 520, 71, 18, (solid_kit(PUR, ORG, PUR, PUR), solid_kit(W, PUR, PUR, W))),
    (529,  5327, "aus.1", "SYD", "Sydney FC", "Sydney FC", 527, 74, 18, (solid_kit(SKY, NVY, NVY, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (530,  8352, "aus.1", "WEL", "Wellington", "Well. Phoenix", 523, 72, 18, (stripe_kit(YEL, BK, BK, YEL), solid_kit(W, BK, BK, W))),
]


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    aus_fallback: dict[int, tuple] = {}

    def dl_aus_crest(tidx: int, eid: int, abbr: str, home_kit: tuple) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            aus_fallback[tidx] = ("stripes", home_kit[1], home_kit[2], YEL, abbr[:3])
            print(f"  [fallback] AUS team {tidx} (ESPN {eid}) -> custom shield")

    print("[fetch_irl_aus] Downloading 11 A-League crests + fetching 10 Irish & 11 A-League rosters...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        crest_futs = [
            ex.submit(dl_aus_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in AUSTRALIA_CLUBS
        ]
        aus_futs = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in AUSTRALIA_CLUBS
        }
        irl_futs = {
            ex.submit(fetch_wiki_roster, wtitle, "IRL", base_ovr, sz): tidx
            for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in IRELAND_CLUBS
        }
        for f in crest_futs:
            f.result()
        aus_rosters = {tidx: fut.result() for fut, tidx in aus_futs.items()}
        irl_rosters = {tidx: fut.result() for fut, tidx in irl_futs.items()}

    # Write scripts/ireland_pd_data.py
    lines = ["#!/usr/bin/env python3", '"""ireland_pd_data.py - Official 2026 League of Ireland Premier Division (10 clubs, team_idx 378..387)."""', "", "IRELAND_PD_26_27: dict[int, dict] = {"]
    for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in IRELAND_CLUBS:
        lines.append(f"    {tidx}: {{  # Wiki {wtitle}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        lines.append(f'        "logo": {lmode!r},')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in irl_rosters[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    (SCRIPTS_DIR / "ireland_pd_data.py").write_text("\n".join(lines), encoding="utf-8")
    print("[fetch_irl_aus] Wrote scripts/ireland_pd_data.py (10 clubs)")

    # Write scripts/australia_al_data.py
    lines = ["#!/usr/bin/env python3", '"""australia_al_data.py - Official 2026/2027 Australian A-League Men (11 clubs, team_idx 520..530)."""', "", "AUSTRALIA_AL_26_27: dict[int, dict] = {"]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in AUSTRALIA_CLUBS:
        lines.append(f"    {tidx}: {{  # ESPN {eid}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        if tidx in aus_fallback:
            lines.append(f'        "logo": ("custom", {aus_fallback[tidx]!r}),')
        else:
            lines.append(f'        "logo": ("official", {tidx}),')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in aus_rosters[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    (SCRIPTS_DIR / "australia_al_data.py").write_text("\n".join(lines), encoding="utf-8")
    print("[fetch_irl_aus] Wrote scripts/australia_al_data.py (11 clubs)")


if __name__ == "__main__":
    main()
