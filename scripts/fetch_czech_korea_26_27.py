#!/usr/bin/env python3
"""
fetch_czech_korea_26_27.py - Fetches live 2026/27 Czech First League (16 clubs,
team_idx 504..519) and 2026 South Korean K League (15 clubs: 12 K League 1 +
Suwon Bluewings, Daegu FC, Busan IPark, team_idx 479..493) squads from Wikipedia
{{fs player}} templates with strictly ordered 4-3-3 Starting XI + 5 Subs + Reserves.
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_england_26_27 import DARK_NATS, SCRIPTS_DIR, TAN_NATS, ascii_clean
from fetch_sweden_poland_26_27 import WIKI_NAT_MAP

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
PUR = (98, 36, 148)
CLR = (138, 22, 46)

# 16 Czech Chance Liga clubs (team_idx 504..519)
CZECH_CLUBS = [
    (504, "1._FC_Slovácko",        ("keep", 504), "SLO", "Slovacko", "1. FC Slovacko", 514, 72, 19, (solid_kit(W, BLU, BLU, W), solid_kit(BLU, W, BLU, BLU))),
    (505, "FC_Zbrojovka_Brno",     ("keep", 505), "BRN", "Zbrojovka", "Zbrojovka Brno", 509, 71, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (506, "FK_Pardubice",          ("custom", ("solid", RED, W, YEL, "FKP")), "PAR", "Pardubice", "FK Pardubice", 510, 71, 19, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (507, "FC_Baník_Ostrava",      ("keep", 507), "OST", "Banik Ost.", "Banik Ostrava", 518, 76, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (508, "Bohemians_1905",        ("keep", 508), "BOH", "Bohemians", "Bohemians 1905", 516, 73, 19, (stripe_kit(GRN, W, W, GRN), solid_kit(BK, GRN, BK, BK))),
    (509, "SK_Líšeň",              ("custom", ("solid", CLR, W, YEL, "ART")), "ART", "Artis Brno", "SK Artis Brno", 505, 70, 19, (solid_kit(CLR, W, CLR, CLR), solid_kit(W, CLR, CLR, W))),
    (510, "FC_Hradec_Králové",     ("keep", 510), "H.K", "Hradec Kr.", "Hradec Kralove", 506, 73, 19, (solid_kit(W, BK, BK, W), solid_kit(BK, W, BK, BK))),
    (511, "FK_Jablonec",           ("keep", 511), "FKJ", "FK Jablonec", "FK Jablonec", 517, 74, 19, (solid_kit(GRN, W, GRN, GRN), solid_kit(W, GRN, GRN, W))),
    (512, "FK_Mladá_Boleslav",     ("keep", 512), "BOL", "Ml. Boleslav", "Mlada Boleslav", 517, 74, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (513, "FK_Teplice",            ("keep", 513), "TEP", "FK Teplice", "FK Teplice", 517, 72, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (514, "FC_Zlín",               ("custom", ("solid", YEL, BLU, W, "ZLN")), "ZLN", "FC Zlin", "FC Zlin", 504, 71, 19, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(BLU, YEL, BLU, BLU))),
    (515, "SK_Sigma_Olomouc",      ("keep", 515), "OLO", "Olomouc", "Sigma Olomouc", 507, 74, 19, (solid_kit(BLU, W, W, BLU), solid_kit(W, BLU, BLU, W))),
    (516, "SK_Slavia_Prague",      ("keep", 516), "SLA", "Slavia", "Slavia Praha", 518, 79, 20, (solid_kit(RED, W, W, RED), solid_kit(BK, RED, BK, BK))),
    (517, "FC_Slovan_Liberec",     ("keep", 517), "LIB", "Liberec", "Slovan Liberec", 511, 75, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, BLU, W))),
    (518, "AC_Sparta_Prague",      ("keep", 518), "SPA", "Sparta", "Sparta Praha", 516, 79, 20, (solid_kit(CLR, W, W, BK), solid_kit(W, CLR, CLR, W))),
    (519, "FC_Viktoria_Plzeň",     ("keep", 519), "PLZ", "Vikt. Plzen", "Viktoria Plzen", 518, 78, 20, (stripe_kit(RED, BLU, BLU, RED), solid_kit(W, RED, BLU, W))),
]

# 15 South Korean K League clubs (team_idx 479..493)
KOREA_CLUBS = [
    (479, "Busan_IPark",              ("keep", 479), "BS",  "Busan IPark", "Busan IPark", 493, 71, 19, (solid_kit(RED, W, BK, RED), solid_kit(W, RED, W, W))),
    (480, "FC_Anyang",                ("custom", ("solid", PUR, W, YEL, "FCA")), "ANY", "FC Anyang", "FC Anyang", 483, 72, 19, (solid_kit(PUR, W, PUR, PUR), solid_kit(W, PUR, W, W))),
    (481, "Daegu_FC",                 ("keep", 481), "DG",  "Daegu FC", "Daegu FC", 490, 72, 19, (solid_kit(SKY, NVY, SKY, SKY), solid_kit(W, SKY, W, W))),
    (482, "Daejeon_Hana_Citizen",     ("keep", 482), "DJ",  "Daejeon", "Daejeon Citizen", 489, 74, 19, (solid_kit(CLR, GRN, CLR, CLR), solid_kit(W, CLR, W, W))),
    (483, "FC_Seoul",                 ("keep", 483), "SE",  "FC Seoul", "FC Seoul", 492, 77, 20, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (484, "Gangwon_FC",               ("keep", 484), "GW",  "Gangwon FC", "Gangwon FC", 483, 74, 19, (solid_kit(ORG, BK, ORG, ORG), solid_kit(W, ORG, W, W))),
    (485, "Gimcheon_Sangmu_FC",       ("keep", 485), "GIM", "Gimcheon", "Gimcheon Sangmu", 490, 75, 19, (solid_kit(RED, NVY, NVY, RED), solid_kit(W, NVY, W, W))),
    (486, "Gwangju_FC",               ("custom", ("solid", YEL, RED, BK, "GWA")), "GWA", "Gwangju FC", "Gwangju FC", 489, 74, 19, (solid_kit(YEL, RED, YEL, YEL), solid_kit(W, YEL, W, W))),
    (487, "Incheon_United_FC",        ("keep", 487), "IC",  "Incheon Utd", "Incheon United", 483, 74, 19, (stripe_kit(BLU, BK, BK, BK), solid_kit(W, BLU, W, W))),
    (488, "Jeju_SK_FC",               ("keep", 488), "JJ",  "Jeju SK", "Jeju SK FC", 489, 74, 19, (solid_kit(ORG, W, ORG, ORG), solid_kit(W, ORG, W, W))),
    (489, "Jeonbuk_Hyundai_Motors",   ("keep", 489), "JB",  "Jeonbuk", "Jeonbuk Hyundai", 493, 77, 20, (solid_kit((32, 168, 62), NVY, (32, 168, 62), (32, 168, 62)), solid_kit(W, (32, 168, 62), W, W))),
    (490, "Pohang_Steelers",          ("keep", 490), "PH",  "Pohang", "Pohang Steelers", 493, 76, 19, (stripe_kit(RED, BK, BK, BK), solid_kit(W, RED, BK, W))),
    (491, "Bucheon_FC_1995",          ("custom", ("solid", RED, BK, W, "BCH")), "BCH", "Bucheon FC", "Bucheon FC 1995", 487, 72, 19, (solid_kit(RED, BK, BK, RED), solid_kit(W, RED, W, W))),
    (492, "Suwon_Samsung_Bluewings",  ("keep", 492), "SW",  "Suwon BW", "Suwon Bluewings", 483, 73, 19, (solid_kit(BLU, W, BLU, BLU), solid_kit(W, BLU, W, W))),
    (493, "Ulsan_HD_FC",              ("keep", 493), "UL",  "Ulsan HD", "Ulsan HD FC", 489, 77, 20, (solid_kit(BLU, YEL, BLU, BLU), solid_kit(W, BLU, W, W))),
]


def fetch_wiki_roster(wiki_title: str, default_nat: str, base_ovr: int, target_size: int) -> list[tuple]:
    api_url = (
        "https://en.wikipedia.org/w/api.php?action=parse&prop=wikitext&format=json&redirects=1&page="
        + urllib.parse.quote(wiki_title)
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": "FIFA26NDS/1.0 (https://example.org)"})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=15).read())
        wt = data.get("parse", {}).get("wikitext", {}).get("*", "")
    except Exception:
        wt = ""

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
        m = re.search(r"\[\[(?:[^|\]]+\|)?([^\]]+)\]\]", raw_name)
        clean_name = m.group(1) if m else re.sub(r"[\[\]']", "", raw_name)
        clean_name = re.sub(r"\s*\([^)]*\)", "", clean_name)
        clean_name = ascii_clean(clean_name)
        if not clean_name or len(clean_name) < 2 or any(ch.isdigit() for ch in clean_name):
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

        nat_raw = kv.get("nat", default_nat).upper()[:3]
        nat = WIKI_NAT_MAP.get(nat_raw, default_nat)
        skin = 4 if nat in DARK_NATS else (1 if nat in TAN_NATS else 0)
        hair_c = 1 if nat in {"CZE", "SVK", "POL", "SWE", "NOR", "DEN", "GER"} else 0
        parsed.append({"fn": fn, "ln": ln, "num": num, "nat": nat, "grp": grp, "skin": skin, "hair_c": hair_c})

    next_num = 1
    for p in parsed:
        if p["num"] == 0:
            while next_num in used_nums:
                next_num += 1
            p["num"] = min(99, next_num)
            used_nums.add(p["num"])

    gks = sorted([p for p in parsed if p["grp"] == "GK"], key=lambda x: x["num"])
    defs = sorted([p for p in parsed if p["grp"] == "DEF"], key=lambda x: x["num"])
    mids = sorted([p for p in parsed if p["grp"] == "MID"], key=lambda x: x["num"])
    fwds = sorted([p for p in parsed if p["grp"] == "FWD"], key=lambda x: x["num"])

    used_ids = set()
    fb_fn = "Min-Jae" if default_nat == "KOR" else "Tomas"
    fb_ln = "Kim" if default_nat == "KOR" else "Novak"

    def pop_from(pri, fbs):
        for src in [pri] + fbs:
            for item in src:
                if id(item) not in used_ids:
                    used_ids.add(id(item))
                    return item
        return {"fn": fb_fn, "ln": fb_ln, "num": 40 + len(used_ids), "nat": default_nat, "grp": "MID",
                "skin": 1 if default_nat == "KOR" else 0, "hair_c": 0}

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
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 181, role, foot, base_ovr, p["skin"], 6, p["hair_c"]))

    sub_specs = [
        ("GK", gks, [defs, mids, fwds]),
        ("CB", defs, [mids, fwds, gks]),
        ("RB", defs, [fwds, mids, gks]),
        ("CM", mids, [defs, fwds, gks]),
        ("ST", fwds, [mids, defs, gks]),
    ]
    for role, pri, fbs in sub_specs:
        p = pop_from(pri, fbs)
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 180, role, "R", max(66, base_ovr - 2), p["skin"], 6, p["hair_c"]))

    remaining = sorted([p for p in parsed if id(p) not in used_ids], key=lambda x: x["num"])
    grp_to_role = {"GK": "GK", "DEF": "CB", "MID": "CM", "FWD": "ST"}
    for p in remaining[: max(0, target_size - 16)]:
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], 179, grp_to_role[p["grp"]], "R", max(65, base_ovr - 3), p["skin"], 6, p["hair_c"]))

    return squad


def main() -> None:
    print(f"[fetch_cze_kor] Fetching 16 Czech & 15 South Korean 2026/27 squads from Wikipedia...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        cze_futs = {
            ex.submit(fetch_wiki_roster, wtitle, "CZE", base_ovr, sz): tidx
            for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in CZECH_CLUBS
        }
        kor_futs = {
            ex.submit(fetch_wiki_roster, wtitle, "KOR", base_ovr, sz): tidx
            for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in KOREA_CLUBS
        }
        cze_rosters = {tidx: fut.result() for fut, tidx in cze_futs.items()}
        kor_rosters = {tidx: fut.result() for fut, tidx in kor_futs.items()}

    def write_mod(path: Path, var_name: str, clubs: list, rosters: dict, doc: str) -> None:
        lines = ["#!/usr/bin/env python3", f'"""{doc}"""', "", f"{var_name}: dict[int, dict] = {{"]
        for tidx, wtitle, lmode, abbr, short, full, rival, base_ovr, sz, kits in clubs:
            lines.append(f"    {tidx}: {{  # Wiki {wtitle}")
            lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
            lines.append(f'        "logo": {lmode!r},')
            lines.append(f'        "kits": {kits!r},')
            lines.append('        "players": [')
            for pl in rosters[tidx]:
                lines.append(f"            {pl!r},")
            lines.append("        ],")
            lines.append("    },")
        lines.extend(["}", ""])
        path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[fetch_cze_kor] Wrote {path} ({len(clubs)} clubs)")

    write_mod(SCRIPTS_DIR / "czech_fl_data.py", "CZECH_FL_26_27", CZECH_CLUBS, cze_rosters,
              "czech_fl_data.py - Official 2026/2027 Czech First League (16 clubs, team_idx 504..519).")
    write_mod(SCRIPTS_DIR / "korea_kl_data.py", "KOREA_KL_26_27", KOREA_CLUBS, kor_rosters,
              "korea_kl_data.py - Official 2026 South Korean K League (15 clubs, team_idx 479..493).")


if __name__ == "__main__":
    main()
