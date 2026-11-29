#!/usr/bin/env python3
"""
fetch_sweden_poland_26_27.py - Fetches live 2026 Swedish Allsvenskan (16 clubs,
team_idx 314..329) from ESPN and 2026/27 Polish Ekstraklasa (16 clubs,
team_idx 388..403) from Wikipedia {{fs player}} squad templates, generating
strictly ordered 4-3-3 Starting XI + 5 Subs + Reserves squads.
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_england_26_27 import (
    CREST_DIR,
    COUNTRY_TO_CODE,
    DARK_NATS,
    SCRIPTS_DIR,
    TAN_NATS,
    ascii_clean,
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
SKY = (92, 174, 232)
ORG = (238, 118, 18)
CLR = (134, 22, 46)

# 16 Swedish Allsvenskan clubs (team_idx 314..329)
SWEDEN_CLUBS = [
    (314,    994, "swe.1", "AIK", "AIK", "AIK Solna", 317, 76, 19, (solid_kit(BK, YEL, W, BK), solid_kit(W, BK, BK, W))),
    (315,   7834, "swe.1", "BKH", "BK Hacken", "BK Hacken", 323, 76, 19, (stripe_kit(YEL, BK, BK, YEL), solid_kit(W, BK, BK, W))),
    (316,  20856, "swe.1", "DEG", "Degerfors", "Degerfors IF", 328, 70, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (317,   2339, "swe.1", "DIF", "Djurgarden", "Djurgardens IF", 314, 77, 19, (stripe_kit(SKY, NVY, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (318,   8222, "swe.1", "GAI", "GAIS", "GAIS Goteborg", 323, 73, 19, (stripe_kit(GRN, BK, BK, GRN), solid_kit(W, GRN, BK, W))),
    (319,   3017, "swe.1", "HBK", "Halmstad", "Halmstads BK", 326, 72, 19, (solid_kit(BLU, BK, BK, BLU), solid_kit(W, BLU, BLU, W))),
    (320,   2495, "swe.1", "HAM", "Hammarby", "Hammarby IF", 314, 77, 19, (solid_kit(W, GRN, GRN, W), solid_kit(GRN, W, GRN, GRN))),
    (321,   8221, "swe.1", "BP",  "Brommapojk.", "IF Brommapojk.", 317, 72, 19, (stripe_kit(RED, BK, BK, RED), solid_kit(W, RED, BK, W))),
    (322,    529, "swe.1", "ELF", "IF Elfsborg", "IF Elfsborg", 323, 76, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (323,   2556, "swe.1", "IFK", "Goteborg", "IFK Goteborg", 326, 75, 19, (stripe_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (324,   8547, "swe.1", "SIR", "IK Sirius", "IK Sirius", 314, 73, 19, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, BK, W))),
    (325,   3052, "swe.1", "KFF", "Kalmar FF", "Kalmar FF", 326, 72, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (326,   2720, "swe.1", "MFF", "Malmo FF", "Malmo FF", 323, 79, 20, (solid_kit(SKY, W, W, SKY), solid_kit(NVY, SKY, NVY, NVY))),
    (327,  20301, "swe.1", "MJA", "Mjallby AIF", "Mjallby AIF", 326, 75, 19, (solid_kit(YEL, BK, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (328,  22163, "swe.1", "VSK", "Vasteras SK", "Vasteras SK", 316, 71, 19, (stripe_kit(GRN, W, GRN, GRN), solid_kit(W, GRN, GRN, W))),
    (329, 131552, "swe.1", "ORG", "Orgryte IS", "Orgryte IS", 323, 71, 19, (solid_kit(RED, BLU, BLU, RED), solid_kit(W, RED, BLU, W))),
]

# 16 Polish Ekstraklasa clubs (team_idx 388..403):
# (tidx, wiki_title, logo_mode, abbr, short, full, rival, base_ovr, sz, kits)
# Keep original FIFA 11 official crests for the 10 clubs already in slots 389,390,392,393,394,395,396,397,401,403!
POLAND_CLUBS = [
    (388, "Raków_Częstochowa",       ("custom", ("solid", RED, BLU, YEL, "RCZ")), "RCZ", "Rakow", "Rakow Czest.", 395, 76, 19, (solid_kit(RED, BLU, RED, RED), solid_kit(W, RED, BLU, W))),
    (389, "Arka_Gdynia",             ("keep", 389), "ARK", "Arka Gdynia", "Arka Gdynia", 396, 71, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (390, "KS_Cracovia_(football)",  ("keep", 390), "CRA", "Cracovia", "Cracovia Krakow", 397, 74, 19, (stripe_kit(RED, W, W, RED), solid_kit(BK, RED, BK, BK))),
    (391, "Pogoń_Szczecin",          ("custom", ("stripes", CLR, NVY, YEL, "POG")), "POG", "Pogon", "Pogon Szczecin", 395, 76, 19, (stripe_kit(CLR, NVY, NVY, CLR), solid_kit(W, CLR, NVY, W))),
    (392, "Górnik_Zabrze",           ("keep", 392), "GOR", "Gornik", "Gornik Zabrze", 399, 74, 19, (solid_kit(W, RED, W, W), solid_kit(BLU, RED, BLU, BLU))),
    (393, "Jagiellonia_Białystok",   ("keep", 393), "JAG", "Jagiellonia", "Jagiellonia", 397, 77, 20, (stripe_kit(YEL, RED, RED, YEL), solid_kit(BK, YEL, BK, BK))),
    (394, "Korona_Kielce",           ("keep", 394), "KOR", "Korona", "Korona Kielce", 390, 72, 19, (stripe_kit(YEL, RED, RED, YEL), solid_kit(W, RED, RED, W))),
    (395, "Lech_Poznań",             ("keep", 395), "LPO", "Lech Poznan", "Lech Poznan", 397, 78, 20, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (396, "Lechia_Gdańsk",           ("keep", 396), "LGD", "Lechia", "Lechia Gdansk", 389, 72, 19, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (397, "Legia_Warsaw",            ("keep", 397), "LEG", "Legia", "Legia Warszawa", 395, 78, 20, (solid_kit(W, GRN, BK, W), solid_kit(GRN, W, GRN, GRN))),
    (398, "Piast_Gliwice",           ("custom", ("stripes", RED, BLU, W, "PIA")), "PIA", "Piast", "Piast Gliwice", 392, 74, 19, (solid_kit(BLU, RED, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (399, "GKS_Katowice",            ("custom", ("tricolor", YEL, GRN, BK, "GKS")), "GKS", "Katowice", "GKS Katowice", 392, 72, 19, (solid_kit(YEL, GRN, BK, YEL), solid_kit(BK, YEL, BK, BK))),
    (400, "Motor_Lublin",            ("custom", ("solid", YEL, BLU, W, "MOT")), "MOT", "Motor Lub.", "Motor Lublin", 397, 72, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(W, BLU, BLU, W))),
    (401, "Widzew_Łódź",             ("keep", 401), "WID", "Widzew Lodz", "Widzew Lodz", 397, 74, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (402, "Radomiak_Radom",          ("custom", ("solid", GRN, W, YEL, "RAD")), "RAD", "Radomiak", "Radomiak Radom", 394, 72, 19, (solid_kit(GRN, W, GRN, GRN), solid_kit(W, GRN, GRN, W))),
    (403, "Zagłębie_Lubin",          ("keep", 403), "ZAG", "Zaglebie", "Zaglebie Lubin", 395, 73, 19, (solid_kit(ORG, W, BK, ORG), solid_kit(W, ORG, BK, W))),
]

# 3-letter FIFA code -> our NAT code (fallback to POL)
WIKI_NAT_MAP = {
    "POL": "POL", "ESP": "ESP", "POR": "POR", "FRA": "FRA", "GER": "GER",
    "ITA": "ITA", "ENG": "ENG", "BRA": "BRA", "ARG": "ARG", "NED": "NED",
    "BEL": "BEL", "CRO": "CRO", "SRB": "SRB", "SVK": "SVK", "CZE": "CZE",
    "SVN": "SVN", "BIH": "BIH", "UKR": "UKR", "SWE": "SWE", "NOR": "NOR",
    "DEN": "DEN", "FIN": "FIN", "ISL": "ISL", "SUI": "SUI", "AUT": "AUT",
    "HUN": "HUN", "ROU": "ROU", "BUL": "BUL", "GRE": "GRE", "TUR": "TUR",
    "GEO": "GEO", "ARM": "ARM", "ALB": "ALB", "KVX": "ALB", "KOS": "ALB",
    "JPN": "JPN", "KOR": "KOR", "USA": "USA", "CAN": "CAN", "COL": "COL",
    "URU": "URU", "ECU": "ECU", "CHI": "CHI", "PAR": "PAR", "PER": "PER",
    "VEN": "VEN", "MEX": "MEX", "MAR": "MAR", "ALG": "ALG", "EGY": "EGY",
    "NGA": "NGA", "GHA": "GHA", "CMR": "CMR", "CIV": "CIV", "SEN": "SEN",
    "COD": "COD", "MLI": "MLI", "RSA": "RSA", "AUS": "AUS", "NZL": "NZL",
    "SCO": "SCO", "WAL": "WAL", "IRL": "IRL", "NIR": "NIR", "ISR": "ISR",
    "RUS": "RUS", "CRC": "CRC", "JAM": "JAM",
}


def fetch_wiki_poland_roster(wiki_title: str, base_ovr: int, target_size: int = 19) -> list[tuple]:
    api_url = (
        "https://en.wikipedia.org/w/api.php?action=parse&prop=wikitext&format=json&page="
        + urllib.parse.quote(wiki_title)
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": "FIFA26NDS/1.0 (https://example.org)"})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read())
    wt = data.get("parse", {}).get("wikitext", {}).get("*", "")

    # Match {{fs player|...}} or {{football squad player|...}}
    entries = re.findall(r"\{\{(?:fs player|football squad player|Fs player)([^}]+)\}\}", wt)
    parsed = []
    used_nums = set()

    for block in entries:
        kv = {}
        for part in block.split("|"):
            if "=" in part:
                k, v = part.split("=", 1)
                kv[k.strip().lower()] = v.strip()
        raw_name = kv.get("name", "")
        # Strip [[link|display]] -> display, and remove Wikipedia disambiguation like (footballer, born 1998)
        m = re.search(r"\[\[(?:[^|\]]+\|)?([^\]]+)\]\]", raw_name)
        clean_name = m.group(1) if m else re.sub(r"[\[\]']", "", raw_name)
        clean_name = re.sub(r"\s*\([^)]*\)", "", clean_name)
        clean_name = ascii_clean(clean_name)
        if not clean_name or len(clean_name) < 2:
            continue
        parts = clean_name.split()
        fn = parts[0][:16] if len(parts) > 1 else ""
        ln = parts[-1][:16]

        try:
            num = int(re.sub(r"\D", "", kv.get("no", "")) or 0)
        except ValueError:
            num = 0
        if num < 1 or num > 99 or num in used_nums:
            num = 0
        else:
            used_nums.add(num)

        pos = kv.get("pos", "MF").upper()
        if "GK" in pos:
            grp = "GK"
        elif "DF" in pos:
            grp = "DEF"
        elif "FW" in pos:
            grp = "FWD"
        else:
            grp = "MID"

        nat_raw = kv.get("nat", "POL").upper()[:3]
        nat = WIKI_NAT_MAP.get(nat_raw, "POL")
        skin = 4 if nat in DARK_NATS else (1 if nat in TAN_NATS else 0)
        hair_c = 1 if nat in {"POL", "SWE", "NOR", "DEN", "FIN", "ISL", "NED", "GER"} else 0
        parsed.append({"fn": fn, "ln": ln, "num": num, "nat": nat, "grp": grp, "skin": skin, "hair_c": hair_c})

    next_num = 1
    for p in parsed:
        if p["num"] == 0:
            while next_num in used_nums:
                next_num += 1
            p["num"] = min(99, next_num)
            used_nums.add(p["num"])

    # Sort each group by jersey number (lower jersey numbers = first-team starters!)
    gks = sorted([p for p in parsed if p["grp"] == "GK"], key=lambda x: x["num"])
    defs = sorted([p for p in parsed if p["grp"] == "DEF"], key=lambda x: x["num"])
    mids = sorted([p for p in parsed if p["grp"] == "MID"], key=lambda x: x["num"])
    fwds = sorted([p for p in parsed if p["grp"] == "FWD"], key=lambda x: x["num"])

    used_ids = set()

    def pop_from(pri, fbs):
        for src in [pri] + fbs:
            for item in src:
                if id(item) not in used_ids:
                    used_ids.add(id(item))
                    return item
        return {"fn": "Jakub", "ln": "Kowalski", "num": 40 + len(used_ids), "nat": "POL", "grp": "MID", "skin": 0, "hair_c": 1}

    xi_roles = ["GK", "RB", "CB", "CB", "LB", "CM", "CDM", "CM", "RW", "ST", "LW"]
    xi_pools = [
        (gks, [defs, mids, fwds]),
        (defs, [mids, fwds, gks]), (defs, [mids, fwds, gks]), (defs, [mids, fwds, gks]), (defs, [mids, fwds, gks]),
        (mids, [fwds, defs, gks]), (mids, [defs, fwds, gks]), (mids, [fwds, defs, gks]),
        (fwds, [mids, defs, gks]), (fwds, [mids, defs, gks]), (fwds, [mids, defs, gks]),
    ]
    squad = []
    for role, (pri, fbs) in zip(xi_roles, xi_pools):
        p = pop_from(pri, fbs)
        foot = "L" if role in ("LB", "LW") else "R"
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 182, role, foot, base_ovr, p["skin"], 6, p["hair_c"]))

    sub_specs = [
        ("GK", gks, [defs, mids, fwds]),
        ("CB", defs, [mids, fwds, gks]),
        ("RB", defs, [fwds, mids, gks]),
        ("CM", mids, [defs, fwds, gks]),
        ("ST", fwds, [mids, defs, gks]),
    ]
    for role, pri, fbs in sub_specs:
        p = pop_from(pri, fbs)
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 181, role, "R", max(66, base_ovr - 2), p["skin"], 6, p["hair_c"]))

    remaining = sorted([p for p in parsed if id(p) not in used_ids], key=lambda x: x["num"])
    grp_to_role = {"GK": "GK", "DEF": "CB", "MID": "CM", "FWD": "ST"}
    for p in remaining[: max(0, target_size - 16)]:
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 180, grp_to_role[p["grp"]], "R", max(65, base_ovr - 3), p["skin"], 6, p["hair_c"]))

    return squad


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    swe_fallback: dict[int, tuple] = {}

    def dl_swe_crest(tidx: int, eid: int, abbr: str, home_kit: tuple) -> None:
        url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
        try:
            download_and_normalize_png(url, CREST_DIR / f"logo_{tidx:04d}.png", 64)
        except Exception:
            swe_fallback[tidx] = ("stripes", home_kit[1], home_kit[2], YEL, abbr[:3])
            print(f"  [fallback] SWE team {tidx} (ESPN {eid}) -> custom shield")

    print(f"[fetch_swe_pol] Downloading {len(SWEDEN_CLUBS)} Swedish crests + fetching 16 Swedish & 16 Polish rosters...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        crest_futs = [
            ex.submit(dl_swe_crest, tidx, eid, abbr, kits[0])
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SWEDEN_CLUBS
        ]
        swe_futs = {
            ex.submit(fetch_espn_roster, lcode, eid, base_ovr, sz): tidx
            for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SWEDEN_CLUBS
        }
        pol_futs = {
            ex.submit(fetch_wiki_poland_roster, wtitle, base_ovr, sz): tidx
            for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in POLAND_CLUBS
        }
        for f in crest_futs:
            f.result()
        swe_rosters = {tidx: fut.result() for fut, tidx in swe_futs.items()}
        pol_rosters = {tidx: fut.result() for fut, tidx in pol_futs.items()}

    # Write scripts/sweden_al_data.py
    lines = ["#!/usr/bin/env python3", '"""sweden_al_data.py - Official 2026 Swedish Allsvenskan (16 clubs, team_idx 314..329)."""', "", "SWEDEN_AL_26_27: dict[int, dict] = {"]
    for tidx, eid, lcode, abbr, short, full, rival, base_ovr, sz, kits in SWEDEN_CLUBS:
        lines.append(f"    {tidx}: {{  # ESPN {eid}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        if tidx in swe_fallback:
            lines.append(f'        "logo": ("custom", {swe_fallback[tidx]!r}),')
        else:
            lines.append(f'        "logo": ("official", {tidx}),')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in swe_rosters[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    (SCRIPTS_DIR / "sweden_al_data.py").write_text("\n".join(lines), encoding="utf-8")
    print("[fetch_swe_pol] Wrote scripts/sweden_al_data.py (16 clubs)")

    # Write scripts/poland_ek_data.py
    lines = ["#!/usr/bin/env python3", '"""poland_ek_data.py - Official 2026/2027 Polish Ekstraklasa (16 clubs, team_idx 388..403)."""', "", "POLAND_EK_26_27: dict[int, dict] = {"]
    for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in POLAND_CLUBS:
        lines.append(f"    {tidx}: {{  # Wiki {wtitle}")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        lines.append(f'        "logo": {lmode!r},')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in pol_rosters[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    (SCRIPTS_DIR / "poland_ek_data.py").write_text("\n".join(lines), encoding="utf-8")
    print("[fetch_swe_pol] Wrote scripts/poland_ek_data.py (16 clubs)")


if __name__ == "__main__":
    main()
