#!/usr/bin/env python3
"""
fetch_italy_sb_26_27.py - Fetches live 2026/27 Italian Serie B (22 slots:
20 Serie B + Catania & Union Brescia, team_idx 206..227) official crests,
official Serie BKT league logo (l32), and strictly ordered 4-3-3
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
RED = (206, 18, 34)
BLU = (18, 72, 188)
NVY = (18, 34, 82)
YEL = (246, 204, 24)
GRN = (18, 134, 64)
SKY = (92, 174, 232)
PNK = (232, 128, 168)
CLR = (138, 22, 46)

# 22 Serie B clubs (team_idx 206..227)
SERIE_B_CLUBS = [
    (206,   3345, "ita.2", "ARE", "Arezzo", "SS Arezzo", 213, 70, 19, (solid_kit(CLR, W, W, CLR), solid_kit(W, CLR, CLR, W))),
    (207,   3346, "ita.2", "ASC", "Ascoli", "Ascoli", 211, 70, 19, (stripe_kit(W, BK, BK, W), solid_kit(RED, W, BK, RED))),
    (208,   4059, "ita.2", "BEN", "Benevento", "Benevento", 223, 71, 19, (stripe_kit(YEL, RED, RED, RED), solid_kit(W, RED, RED, W))),
    (209,   3988, "ita.2", "CAR", "Carrarese", "Carrarese", 220, 70, 19, (solid_kit(BLU, YEL, BLU, BLU), solid_kit(YEL, BLU, BLU, YEL))),
    (210,   3257, "ita.2", "CTZ", "Catanzaro", "US Catanzaro", 215, 72, 19, (stripe_kit(YEL, RED, RED, RED), solid_kit(W, RED, RED, W))),
    (211,   3337, "ita.2", "CES", "Cesena", "Cesena FC", 217, 72, 19, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (212,   4050, "ita.2", "CRE", "Cremonese", "Cremonese", 216, 73, 19, (stripe_kit(RED, (148, 152, 158), (148, 152, 158), RED), solid_kit(W, RED, RED, W))),
    (213,   2574, "ita.2", "EMP", "Empoli", "Empoli FC", 193, 74, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (214,    119, "ita.2", "VER", "Verona", "Hellas Verona", 224, 75, 19, (solid_kit(NVY, YEL, NVY, NVY), solid_kit(YEL, NVY, NVY, YEL))),
    (215,   3975, "ita.2", "JVS", "Juve Stabia", "Juve Stabia", 223, 71, 19, (stripe_kit(YEL, BLU, BLU, YEL), solid_kit(W, BLU, BLU, W))),
    (216,   3991, "ita.2", "MAN", "Mantova", "Mantova 1911", 212, 71, 19, (solid_kit(W, RED, W, W), solid_kit(RED, W, RED, RED))),
    (217,   2573, "ita.2", "MOD", "Modena", "Modena FC", 187, 72, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(W, BLU, BLU, W))),
    (218,   3952, "ita.2", "PAD", "Padova", "Calcio Padova", 224, 71, 19, (solid_kit(W, RED, W, W), solid_kit(RED, W, RED, RED))),
    (219,   2923, "ita.2", "PAL", "Palermo", "Palermo FC", 226, 74, 19, (solid_kit(PNK, BK, BK, BK), solid_kit(W, PNK, BK, W))),
    (220,   3956, "ita.2", "PIS", "Pisa", "Pisa SC", 213, 73, 19, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, BK, W))),
    (221,   2734, "ita.2", "SAM", "Sampdoria", "Sampdoria", 194, 74, 19, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (222,  11139, "ita.2", "SUD", "Sudtirol", "FC Sudtirol", 214, 71, 19, (solid_kit(W, RED, W, W), solid_kit(RED, W, RED, RED))),
    (223,   4055, "ita.2", "AVE", "Avellino", "US Avellino", 208, 71, 19, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (224,    120, "ita.2", "VIC", "Vicenza", "LR Vicenza", 214, 71, 19, (stripe_kit(RED, W, W, RED), solid_kit(NVY, W, NVY, NVY))),
    (225,  11137, "ita.2", "ENT", "Entella", "Virtus Entella", 221, 70, 19, (stripe_kit(SKY, W, SKY, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (226,   3258, "ita.coppa_italia", "CAT", "Catania", "Catania FC", 219, 71, 19, (stripe_kit(RED, SKY, NVY, NVY), solid_kit(W, RED, NVY, W))),
    (227, 131836, "ita.coppa_italia", "BRE", "Brescia", "Union Brescia", 186, 72, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
]

ITA_SB_LOGOS = {
    "l32": "https://a.espncdn.com/i/leaguelogos/soccer/500/13.png",
}


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[fetch_italy_sb] Downloading {len(SERIE_B_CLUBS)} official Serie B crests + league logo...")
    fallback_logo: dict[int, int] = {}

    def dl_crest(tidx: int, eid: int) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            # Fallback to original FIFA 11 Brescia crest (188) for Union Brescia
            fallback_logo[tidx] = 188
            print(f"  [fallback] team {tidx} (ESPN {eid}) -> using original EA crest 188")

    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(dl_crest, tidx, eid) for tidx, eid, *_ in SERIE_B_CLUBS]
        for nm, url in ITA_SB_LOGOS.items():
            futs.append(ex.submit(download_and_normalize_png, url, LEAGUE_LOGO_DIR / f"{nm}.png", 64))
        for f in futs:
            f.result()
    print("[fetch_italy_sb] All 22 Serie B crests + Serie BKT league logo ready!")

    print(f"[fetch_italy_sb] Fetching live 2026/27 ESPN rosters for {len(SERIE_B_CLUBS)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SERIE_B_CLUBS
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    out_path = SCRIPTS_DIR / "italy_sb_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""italy_sb_data.py - Official 2026/2027 Italian Serie B (22 clubs, team_idx 206..227)."""',
        "",
        "SERIE_B_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SERIE_B_CLUBS:
        lines.append(f"    {tidx}: {{  # ESPN {eid}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        if tidx in fallback_logo:
            lines.append(f'        "logo": ("copy", {fallback_logo[tidx]}),')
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
    print(f"[fetch_italy_sb] Wrote {out_path} ({len(SERIE_B_CLUBS)} clubs)")


if __name__ == "__main__":
    main()
