#!/usr/bin/env python3
"""
generate_all_26_27.py - Master 2026/2027 dataset & graphics generator for FIFA 26 NDS.

Combines:
  - All 20 La Liga EA Sports clubs (team_idx 272..291)
  - All 22 Segunda Division (LaLiga Hypermotion) clubs (team_idx 292..313)
  - The 8 non-Spanish European giants from generate_top10_26_27.py
    (Arsenal, Man City, Liverpool, Chelsea, Man Utd, Bayern, PSG, Inter)

Generates:
  - data_26_27/rosters_26_27.json  (team renames, player edits, ordered 4-3-3 lineups, UI colors, rivals)
  - data_26_27/gfx_custom/logos/   (copied authentic crests for moved clubs + supersampled 70x70 shields for new clubs)
  - data_26_27/gfx_custom/kits/    (128x128 Home & Away kits with club crests for all 50 clubs)
"""

import csv
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_gfx import decode_a2i6_image, get_entry_bytes, read_archive_entries
from generate_top10_26_27 import (
    KIT_SPECS as TOP10_KIT_SPECS,
    NAT,
    NATURAL_POS_MAP,
    SQUADS_26_27 as TOP10_SQUADS,
    STARTER_SLOTS_433,
    make_stats,
    render_kit_texture,
)
from spain_laliga_data import LALIGA_26_27
from spain_segunda_data import SEGUNDA_26_27
from england_pl_data import PREMIER_LEAGUE_26_27
from england_champ_data import CHAMPIONSHIP_26_27
from england_l1_data import LEAGUE_ONE_26_27
from england_l2_data import LEAGUE_TWO_26_27
from france_l1_data import LIGUE1_26_27
from france_l2_data import LIGUE2_26_27
from germany_bl1_data import BUNDESLIGA_26_27
from germany_bl2_data import BUNDESLIGA2_26_27
from italy_sa_data import SERIE_A_26_27
from italy_sb_data import SERIE_B_26_27
from netherlands_ed_data import EREDIVISIE_26_27
from belgium_pl_data import BELGIUM_PL_26_27
from turkey_sl_data import TURKEY_SL_26_27
from brazil_sa_data import BRAZIL_SA_26_27
from mls_26_27_data import MLS_26_27
from scotland_pl_data import SCOTLAND_PL_26_27
from denmark_sl_data import DENMARK_SL_26_27
from norway_el_data import NORWAY_EL_26_27
from sweden_al_data import SWEDEN_AL_26_27
from poland_ek_data import POLAND_EK_26_27
from czech_fl_data import CZECH_FL_26_27
from korea_kl_data import KOREA_KL_26_27
from austria_bl_data import AUSTRIA_BL_26_27
from switzerland_sl_data import SWITZERLAND_SL_26_27
from ireland_pd_data import IRELAND_PD_26_27
from australia_al_data import AUSTRALIA_AL_26_27
from row_global_data import ROW_GLOBAL_26_27
from classic_world_xi_data import CLASSIC_XI_26_27, WORLD_XI_26_27
from national_teams_data import NATIONAL_TEAMS_26_27
from inject_rosters import PLAYER_RECORD_SIZE

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_ROOT / "data_26_27"
LOGOS_DAT = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "logos.dat"


def render_custom_shield(spec: tuple) -> Image.Image:
    """
    Render a crisp, supersampled (4x -> 70x70 RGBA) football club crest/shield
    with clean metallic gold/white border, club stripes/quarters/tricolor, and bold monogram.
    """
    style, c1, c2, accent, initials = spec
    S = 280  # 4x supersampling for clean anti-aliased edges on 70x70 output
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

    # Build heraldic shield polygon mask
    shield_pts = [
        (36, 30), (140, 20), (244, 30),
        (244, 148), (232, 188), (206, 222),
        (172, 246), (140, 260), (108, 246),
        (74, 222), (48, 188), (36, 148),
    ]
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).polygon(shield_pts, fill=255)

    # Fill shield interior pattern
    interior = Image.new("RGBA", (S, S), (*c1, 255))
    idraw = ImageDraw.Draw(interior)
    if style == "stripes":
        stripe_w = 34
        for i, x in enumerate(range(18, S, stripe_w)):
            col = c1 if i % 2 == 0 else c2
            idraw.rectangle([x, 0, x + stripe_w - 1, S], fill=(*col, 255))
    elif style == "quarters":
        idraw.rectangle([0, 0, S // 2, S // 2], fill=(*c1, 255))
        idraw.rectangle([S // 2, 0, S, S // 2], fill=(*c2, 255))
        idraw.rectangle([0, S // 2, S // 2, S], fill=(*c2, 255))
        idraw.rectangle([S // 2, S // 2, S, S], fill=(*c1, 255))
    elif style == "tricolor":
        idraw.rectangle([0, 0, 102, S], fill=(*c1, 255))
        idraw.rectangle([102, 0, 178, S], fill=(*c2, 255))
        idraw.rectangle([178, 0, S, S], fill=(*accent, 255))
    else:  # solid with bold diagonal sash/stripe
        idraw.rectangle([0, 0, S, S], fill=(*c1, 255))
        idraw.polygon([(20, 230), (65, 255), (260, 55), (215, 25)], fill=(*c2, 255))

    # Top banner bar for clean club identity
    idraw.rectangle([0, 20, S, 76], fill=(*c1, 255))
    idraw.rectangle([0, 72, S, 80], fill=(*accent, 255))

    # Composite masked interior
    img.paste(interior, (0, 0), mask)

    # Crisp outer dark shadow + accent gold/silver shield outline
    draw = ImageDraw.Draw(img)
    draw.polygon(shield_pts, outline=(18, 18, 22, 255), width=14)
    inner_pts = [
        (44, 38), (140, 28), (236, 38),
        (236, 146), (224, 184), (200, 215),
        (168, 238), (140, 250), (112, 238),
        (80, 215), (56, 184), (44, 146),
    ]
    draw.polygon(inner_pts, outline=(*accent, 255), width=8)

    # Central emblem badge circle + bold initials
    cx, cy = 140, 152
    draw.ellipse([cx - 56, cy - 56, cx + 56, cy + 56], fill=(*c1, 255), outline=(*accent, 255), width=8)

    try:
        font = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 44)
    except Exception:
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
        except Exception:
            font = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), initials, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    # Choose high-contrast text color (white or dark)
    lum = 0.299 * c1[0] + 0.587 * c1[1] + 0.114 * c1[2]
    txt_col = (18, 18, 22, 255) if lum > 170 else (250, 250, 252, 255)
    draw.text((cx - tw // 2 - bbox[0], cy - th // 2 - bbox[1]), initials, fill=txt_col, font=font)

    return img.resize((70, 70), Image.Resampling.LANCZOS)


def add_b_team_badge(crest: Image.Image) -> Image.Image:
    """Stamp a crisp 'B' reserve-team badge onto the bottom-right corner of a 70x70 parent crest."""
    out = crest.copy().convert("RGBA")
    draw = ImageDraw.Draw(out)
    draw.ellipse([44, 44, 68, 68], fill=(20, 24, 34, 255), outline=(246, 208, 24, 255), width=2)
    try:
        font = ImageFont.truetype("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 16)
    except Exception:
        font = ImageFont.load_default()
    draw.text((51, 47), "B", fill=(255, 255, 255, 255), font=font)
    return out


def main() -> None:
    # Load original team_idx -> player_indices from teams_base.csv
    team_slots: dict[int, list[int]] = {}
    with (DATA_DIR / "teams_base.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            team_slots[int(row["team_idx"])] = [int(x) for x in row["player_indices"].split()]

    # Build contiguous dedicated player pools (zero cross-league collisions!)
    spain_pool = list(range(6811, 7827))      # 1,016 slots for 42 Spanish clubs
    england_pool = list(range(1643, 2751))    # 1,108 slots for 44 PL + Championship clubs
    eng_l1_pool = list(range(8219, 8768))     # 549 slots for 24 EFL League One clubs
    eng_l2_pool = list(range(8768, 9263))     # 495 slots for 24 EFL League Two clubs
    france_pool = list(range(2751, 3770))     # 1,019 slots for 40 French clubs
    germany_pool = list(range(3770, 4686))    # 916 slots for 36 German clubs
    italy_sa_pool = list(range(4686, 5206))   # 520 slots for 20 Serie A clubs
    italy_sb_pool = list(range(5206, 5734))   # 528 slots for 22 Serie B clubs
    ned_pool = list(range(1204, 1643))        # 439 slots for 18 Eredivisie clubs
    bel_pool = list(range(283, 684))          # 401 slots for 16 Belgian Pro League clubs
    tur_pool = list(range(9891, 10333))       # 442 slots for 18 Turkish Super Lig clubs
    bra_pool = list(range(684, 1204))         # 520 slots for 20 Brazil Serie A clubs
    mls_pool = list(range(5734, 6124))        # 390 slots for 16 MLS clubs
    sco_pool = list(range(6535, 6811))        # 276 slots for 12 Scottish Premiership clubs
    den_pool = list(range(0, 283))            # 283 slots for 12 Danish Superliga clubs
    nor_pool = list(range(6124, 6535))        # 411 slots for 16 Norwegian Eliteserien clubs
    swe_pool = list(range(7827, 8219))        # 392 slots for 16 Swedish Allsvenskan clubs
    pol_pool = list(range(9502, 9891))        # 389 slots for 16 Polish Ekstraklasa clubs

    # Build unique non-shared pools from teams_base.csv for leagues with shared National Team players
    from collections import Counter
    pid_freq = Counter(p for plist in team_slots.values() for p in plist)
    def unique_pool_for(start_tidx: int, end_tidx: int) -> list[int]:
        seen = set()
        out = []
        for t in range(start_tidx, end_tidx + 1):
            for p in team_slots[t]:
                if pid_freq[p] == 1 and p not in seen:
                    seen.add(p)
                    out.append(p)
        return out

    cze_pool = unique_pool_for(504, 519)      # 387 unique non-shared slots for 16 Czech clubs
    kor_pool = unique_pool_for(479, 493)      # 352 unique non-shared slots for 15 Korean clubs
    aut_pool = unique_pool_for(469, 478)      # 227 unique non-shared slots for 10 Austrian clubs
    sui_pool = unique_pool_for(494, 503)      # 223 unique non-shared slots for 10 Swiss clubs
    irl_pool = unique_pool_for(378, 387)      # 238 unique non-shared slots for 10 Irish clubs
    aus_pool = unique_pool_for(520, 530)      # unique non-shared slots for 11 A-League clubs
    row_pool = unique_pool_for(422, 429)      # 180 unique non-shared slots for 8 Rest of World clubs
    cxi_pool = unique_pool_for(531, 531)      # 26 unique slots for Classic XI
    spain_pool_pos = 0
    england_pool_pos = 0

    all_spain: dict[int, dict] = {}
    all_spain.update(LALIGA_26_27)
    all_spain.update(SEGUNDA_26_27)
    assert len(all_spain) == 42, f"Expected 42 Spanish clubs, got {len(all_spain)}"

    all_england: dict[int, dict] = {}
    all_england.update(PREMIER_LEAGUE_26_27)
    all_england.update(CHAMPIONSHIP_26_27)
    assert len(all_england) == 44, f"Expected 44 English clubs, got {len(all_england)}"

    all_france: dict[int, dict] = {}
    all_france.update(LIGUE1_26_27)
    all_france.update(LIGUE2_26_27)
    assert len(all_france) == 40, f"Expected 40 French clubs, got {len(all_france)}"

    all_germany: dict[int, dict] = {}
    all_germany.update(BUNDESLIGA_26_27)
    all_germany.update(BUNDESLIGA2_26_27)
    assert len(all_germany) == 36, f"Expected 36 German clubs, got {len(all_germany)}"

    player_edits: list[dict] = []
    squad_updates: list[dict] = []
    team_renames: list[dict] = []

    logos_out = DATA_DIR / "gfx_custom" / "logos"
    kits_out = DATA_DIR / "gfx_custom" / "kits"
    logos_out.mkdir(parents=True, exist_ok=True)
    kits_out.mkdir(parents=True, exist_ok=True)

    # Clean stale custom logos/kits so only active ones exist
    for p in logos_out.glob("logo_*.png"):
        p.unlink()
    for p in kits_out.glob("kit_*.png"):
        p.unlink()

    _, logo_offs, logo_payload = read_archive_entries(LOGOS_DAT)

    def load_orig_logo(orig_idx: int) -> Image.Image:
        raw = get_entry_bytes(logo_offs, logo_payload, orig_idx)
        assert raw is not None, f"Missing original logo {orig_idx}"
        return decode_a2i6_image(raw)

    def add_club_roster(tidx: int, roster: list[tuple], slot_ids: list[int],
                        rival: int | None = None, ui_colors: tuple | None = None) -> None:
        squad_entries = []
        for slot_i, (fn, ln, num, nat_code, h_cm, role, foot, ovr, skin, hair_s, hair_c) in enumerate(roster):
            pidx = slot_ids[slot_i]
            pos_cat, nat_pos = NATURAL_POS_MAP[role]
            if slot_i < 11:
                pos_primary, pos_secondary = STARTER_SLOTS_433[slot_i]
            elif slot_i < 16:
                pos_primary = 0x20
                pos_secondary = nat_pos
            else:
                pos_primary = 0x21
                pos_secondary = nat_pos

            player_edits.append({
                "player_idx": pidx,
                "face_id": None,
                "ea_id": 900000 + pidx,
                "first_name": fn,
                "last_name": ln,
                "nationality": NAT[nat_code],
                "hair_color": hair_c,
                "hair_style": hair_s,
                "skin_tone": skin,
                "height_cm": h_cm,
                "pos_category": pos_cat,
                "pos_primary": pos_primary,
                "pos_secondary": pos_secondary,
                "shirt_number": num,
                "preferred_foot": foot,
                "stats_99": make_stats(pos_cat, ovr),
            })
            squad_entries.append({"player_idx": pidx, "shirt_number": num})

        upd: dict = {"team_idx": tidx, "formation": 1, "players": squad_entries}
        if rival is not None:
            upd["rival_idx"] = rival
        if ui_colors is not None:
            upd["ui_colors"] = ui_colors
        squad_updates.append(upd)

    # 1. All Big 5 European Giants are now processed inside their full leagues!
    other_euro_ids: list[int] = []
    kit_count = 0
    logo_count = 0

    for tidx in other_euro_ids:
        club = TOP10_SQUADS[tidx]
        roster = club["players"][: len(team_slots[tidx])]
        add_club_roster(tidx, roster, team_slots[tidx])

        crest = load_orig_logo(tidx)
        home_spec, away_spec = TOP10_KIT_SPECS[tidx]
        render_kit_texture(home_spec, crest).save(kits_out / f"kit_{tidx * 2:04d}.png")
        render_kit_texture(away_spec, crest).save(kits_out / f"kit_{tidx * 2 + 1:04d}.png")
        kit_count += 2

    def process_league_group(clubs_dict: dict[int, dict], pool: list[int], label: str) -> int:
        nonlocal logo_count, kit_count
        pos = 0
        for tidx in sorted(clubs_dict.keys()):
            club = clubs_dict[tidx]
            roster = club["players"]
            assert pos + len(roster) <= len(pool), f"{label} player pool exhausted at team {tidx}!"
            slot_ids = pool[pos : pos + len(roster)]
            pos += len(roster)

            team_renames.append({
                "team_idx": tidx,
                "abbr": club["abbr"],
                "short_name": club["short"],
                "full_name": club["full"],
            })

            ltype, lval = club["logo"]
            official_png = DATA_DIR / "gfx_custom" / "official_crests" / f"logo_{tidx:04d}.png"
            if ltype == "keep":
                crest = load_orig_logo(lval)
            elif ltype == "copy":
                crest = load_orig_logo(lval)
                crest.save(logos_out / f"logo_{tidx:04d}.png")
                logo_count += 1
            elif ltype == "copy_b":
                crest = add_b_team_badge(load_orig_logo(lval))
                crest.save(logos_out / f"logo_{tidx:04d}.png")
                logo_count += 1
            elif ltype in ("custom", "official"):
                if official_png.is_file():
                    crest = Image.open(official_png).convert("RGBA")
                    if crest.size != (70, 70):
                        crest = crest.resize((70, 70), Image.Resampling.LANCZOS)
                elif ltype == "custom":
                    crest = render_custom_shield(lval)
                else:
                    crest = load_orig_logo(lval)
                crest.save(logos_out / f"logo_{tidx:04d}.png")
                logo_count += 1
            else:
                raise ValueError(f"Unknown logo mode: {ltype}")

            home_spec, away_spec = club["kits"]
            render_kit_texture(home_spec, crest).save(kits_out / f"kit_{tidx * 2:04d}.png")
            render_kit_texture(away_spec, crest).save(kits_out / f"kit_{tidx * 2 + 1:04d}.png")
            kit_count += 2

            ui_colors = (home_spec[1], home_spec[2])
            add_club_roster(tidx, roster, slot_ids, rival=club["rival"], ui_colors=ui_colors)
        return pos

    # 2. Process all 92 English clubs (PL 20 + Championship 24 + League One 24 + League Two 24)
    england_pool_pos = process_league_group(all_england, england_pool, "England PL/Champ")
    eng_l1_pos = process_league_group(LEAGUE_ONE_26_27, eng_l1_pool, "England L1")
    eng_l2_pos = process_league_group(LEAGUE_TWO_26_27, eng_l2_pool, "England L2")

    # 3. Process all 40 French clubs (20 Ligue 1 + 20 Ligue 2)
    france_pool_pos = process_league_group(all_france, france_pool, "France")

    # 4. Process all 36 German clubs (18 Bundesliga + 18 2. Bundesliga)
    germany_pool_pos = process_league_group(all_germany, germany_pool, "Germany")

    # 5. Process all 42 Italian clubs (20 Serie A + 22 Serie B)
    italy_sa_pos = process_league_group(SERIE_A_26_27, italy_sa_pool, "Italy Serie A")
    italy_sb_pos = process_league_group(SERIE_B_26_27, italy_sb_pool, "Italy Serie B")

    # 6. Process Netherlands, Belgium, Turkey, Brazil, MLS, & Scotland
    ned_pos = process_league_group(EREDIVISIE_26_27, ned_pool, "Netherlands Eredivisie")
    bel_pos = process_league_group(BELGIUM_PL_26_27, bel_pool, "Belgium Pro League")
    tur_pos = process_league_group(TURKEY_SL_26_27, tur_pool, "Turkey Super Lig")
    bra_pos = process_league_group(BRAZIL_SA_26_27, bra_pool, "Brazil Serie A")
    mls_pos = process_league_group(MLS_26_27, mls_pool, "MLS")
    sco_pos = process_league_group(SCOTLAND_PL_26_27, sco_pool, "Scotland Premiership")
    den_pos = process_league_group(DENMARK_SL_26_27, den_pool, "Denmark Superliga")
    nor_pos = process_league_group(NORWAY_EL_26_27, nor_pool, "Norway Eliteserien")
    swe_pos = process_league_group(SWEDEN_AL_26_27, swe_pool, "Sweden Allsvenskan")
    pol_pos = process_league_group(POLAND_EK_26_27, pol_pool, "Poland Ekstraklasa")
    cze_pos = process_league_group(CZECH_FL_26_27, cze_pool, "Czech First League")
    kor_pos = process_league_group(KOREA_KL_26_27, kor_pool, "South Korea K League")
    aut_pos = process_league_group(AUSTRIA_BL_26_27, aut_pool, "Austria Bundesliga")
    sui_pos = process_league_group(SWITZERLAND_SL_26_27, sui_pool, "Switzerland Super League")
    irl_pos = process_league_group(IRELAND_PD_26_27, irl_pool, "Ireland Premier Division")
    aus_pos = process_league_group(AUSTRALIA_AL_26_27, aus_pool, "Australia A-League")
    row_pos = process_league_group(ROW_GLOBAL_26_27, row_pool, "Rest of World")
    cxi_pos = process_league_group(CLASSIC_XI_26_27, cxi_pool, "Classic XI")

    # 7. Process all 42 Spanish clubs (20 La Liga + 22 Segunda Division)
    spain_pool_pos = process_league_group(all_spain, spain_pool, "Spain")

    # 8. Process World XI (532) using 21 dedicated unused tail slots from spain_pool
    #    so World XI has its own independent 4-3-3 Starter/Sub/Reserve pos1 without
    #    mutating any star's club lineup!
    wxi_pool = spain_pool[spain_pool_pos : spain_pool_pos + 30]
    wxi_pos = process_league_group(WORLD_XI_26_27, wxi_pool, "World XI")

    # 9. Process all 39 National Teams (430..468) using dedicated unused player_idx
    #    slots from players.dat so ALL 533/533 teams in FIFA_26.nds have zero
    #    player_idx collisions and independent strict 4-3-3 lineups!
    players_dat = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "players.dat"
    total_players = players_dat.stat().st_size // PLAYER_RECORD_SIZE
    used_pids = {p["player_idx"] for p in player_edits}
    nt_pool = [i for i in range(total_players) if i not in used_pids]
    nt_pos = process_league_group(NATIONAL_TEAMS_26_27, nt_pool, "National Teams")

    out_json = DATA_DIR / "rosters_26_27.json"
    payload = {
        "_schema_notes": {
            "description": "FIFA 26 (2026/2027) — COMPLETE 533/533 Teams (28 divisions + ROW + 39 National Teams + Classic XI + World XI)",
            "total_teams_updated": len(squad_updates),
            "total_players_updated": len(player_edits),
            "row_pool_used": f"{row_pos}/{len(row_pool)}",
            "classic_xi_used": f"{cxi_pos}/{len(cxi_pool)}",
            "world_xi_used": f"{wxi_pos}/{len(wxi_pool)}",
            "national_teams_used": f"{nt_pos}/{len(nt_pool)}",
            "spain_pool_used": f"{spain_pool_pos + wxi_pos}/{len(spain_pool)}",
        },
        "team_renames": team_renames,
        "player_edits": player_edits,
        "squad_updates": squad_updates,
    }
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    print(
        f"[generate_all] Updated {len(squad_updates)}/533 teams ({len(player_edits)} players | "
        f"ROW {row_pos}/{len(row_pool)}, NT {nt_pos}/{len(nt_pool)}, CXI {cxi_pos}, WXI {wxi_pos}) -> {out_json}"
    )
    print(f"[generate_all] Generated {logo_count} custom/moved logos -> {logos_out}")
    print(f"[generate_all] Generated {kit_count} Home/Away kits -> {kits_out}")


if __name__ == "__main__":
    main()
