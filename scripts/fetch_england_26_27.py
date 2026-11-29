#!/usr/bin/env python3
"""
fetch_england_26_27.py - Fetches live 2026/27 English Premier League (20 clubs)
and EFL Championship (24 clubs) official crests, official league logos, and
real 2026/27 squads from ESPN, generating:
  - data_26_27/gfx_custom/official_crests/logo_{tidx:04d}.png (44 English club crests)
  - data_26_27/gfx_custom/league_logos/{filename}.png         (6 modern league logos)
  - scripts/england_pl_data.py                                (20 Premier League clubs, 66..85)
  - scripts/england_champ_data.py                             (24 Championship clubs, 86..109)
"""

import io
import json
import re
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CREST_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "official_crests"
LEAGUE_LOGO_DIR = WORKSPACE_ROOT / "data_26_27" / "gfx_custom" / "league_logos"
SCRIPTS_DIR = WORKSPACE_ROOT / "scripts"

# Full FIFA 11 nationality map (country name -> 3-letter code used in NAT)
COUNTRY_TO_CODE = {
    "England": "ENG", "Spain": "ESP", "France": "FRA", "Germany": "GER",
    "Italy": "ITA", "Brazil": "BRA", "Argentina": "ARG", "Portugal": "POR",
    "Netherlands": "NED", "Belgium": "BEL", "Croatia": "CRO", "Uruguay": "URU",
    "Colombia": "COL", "Norway": "NOR", "Sweden": "SWE", "Denmark": "DEN",
    "Switzerland": "SUI", "Austria": "AUT", "Poland": "POL", "Ukraine": "UKR",
    "Turkey": "TUR", "Türkiye": "TUR", "Morocco": "MAR", "Egypt": "EGY",
    "Senegal": "SEN", "Ivory Coast": "CIV", "Côte d'Ivoire": "CIV",
    "Cameroon": "CMR", "Ghana": "GHA", "Ecuador": "ECU", "Canada": "CAN",
    "United States": "USA", "USA": "USA", "Japan": "JPN", "South Korea": "KOR",
    "Korea Republic": "KOR", "Georgia": "GEO", "Hungary": "HUN", "Greece": "GRE",
    "Serbia": "SRB", "Russia": "RUS", "Algeria": "ALG", "Uzbekistan": "UZB",
    "Northern Ireland": "NIR", "Armenia": "ARM", "Scotland": "SCO",
    "Czech Republic": "CZE", "Czechia": "CZE", "Wales": "WAL", "Ireland": "IRL",
    "Republic of Ireland": "IRL", "Australia": "AUS", "New Zealand": "NZL",
    "Nigeria": "NGA", "Jamaica": "JAM", "Iceland": "ISL", "Finland": "FIN",
    "Slovakia": "SVK", "Slovenia": "SVN", "Bosnia and Herzegovina": "BIH",
    "Bosnia-Herzegovina": "BIH", "Romania": "ROU", "Bulgaria": "BUL",
    "Paraguay": "PAR", "Chile": "CHI", "Mexico": "MEX", "South Africa": "RSA",
    "Congo DR": "COD", "DR Congo": "COD", "Mali": "MLI", "Albania": "ALB",
    "Kosovo": "ALB", "Israel": "ISR", "Venezuela": "VEN", "Peru": "PER",
    "Costa Rica": "CRC", "Guinea": "SEN", "Burkina Faso": "CIV",
    "Gambia": "SEN", "Guinea-Bissau": "POR", "Cape Verde": "POR",
    "Angola": "POR", "Mozambique": "POR", "Zimbabwe": "RSA", "Zambia": "RSA",
    "Kenya": "NGA", "Tunisia": "MAR", "Iraq": "TUR", "Iran": "TUR",
    "Montenegro": "SRB", "North Macedonia": "BUL", "Estonia": "FIN",
    "Lithuania": "POL", "Latvia": "POL", "Luxembourg": "BEL",
    "Trinidad and Tobago": "JAM", "Grenada": "JAM", "Barbados": "JAM",
    "Curacao": "NED", "Curaçao": "NED", "Suriname": "NED", "Haiti": "FRA",
    "Martinique": "FRA", "Guadeloupe": "FRA", "Antigua and Barbuda": "JAM",
    "Montserrat": "JAM", "Guyana": "JAM", "Sierra Leone": "GHA",
    "Liberia": "GHA", "Togo": "GHA", "Benin": "NGA", "Gabon": "CMR",
    "Congo": "COD", "Uganda": "NGA", "Tanzania": "NGA", "Madagascar": "FRA",
    "Comoros": "FRA", "Indonesia": "NED", "Thailand": "JPN", "China": "JPN",
    "Philippines": "ESP", "Panama": "COL", "Honduras": "MEX", "El Salvador": "MEX",
    "Bolivia": "PER", "Cyprus": "GRE", "Malta": "ITA", "Faroe Islands": "DEN",
    "Gibraltar": "ENG", "Dominican Republic": "ESP", "Puerto Rico": "USA",
    "Bermuda": "ENG", "Saint Kitts and Nevis": "JAM", "St. Lucia": "JAM",
}

# Skin tone heuristics by country code (0=light, 1=tan, 2=medium, 3=dark, 4=deep dark)
DARK_NATS = {"NGA", "GHA", "CMR", "CIV", "SEN", "COD", "MLI", "JAM", "RSA"}
TAN_NATS = {"MAR", "ALG", "EGY", "BRA", "COL", "ECU", "MEX", "PAR", "PER", "VEN", "CRC", "JPN", "KOR", "TUR"}

# 20 Premier League clubs (team_idx 66..85):
# (team_idx, espn_id, league_code, abbr, short, full, rival, base_ovr, use_top10, kits)
PL_CLUBS = [
    (66, 359, "eng.1", "ARS", "Arsenal", "Arsenal", 81, 86, True, None),
    (67, 362, "eng.1", "AVL", "Aston Villa", "Aston Villa", 86, 82, False, (
        ("solid", (126, 20, 52), (144, 198, 236), (144, 198, 236), (248, 248, 248), (248, 248, 248), (144, 198, 236)),
        ("solid", (245, 245, 248), (126, 20, 52), (245, 245, 248), (144, 198, 236), (126, 20, 52), (245, 245, 248)),
    )),
    (68, 349, "eng.1", "BOU", "Bournemouth", "AFC Bournemouth", 96, 78, False, (
        ("stripes", (206, 18, 32), (18, 18, 22), (18, 18, 22), (242, 202, 34), (18, 18, 22), (18, 18, 22)),
        ("solid", (245, 245, 248), (206, 18, 32), (245, 245, 248), (18, 18, 22), (18, 18, 22), (245, 245, 248)),
    )),
    (69, 337, "eng.1", "BRE", "Brentford", "Brentford", 74, 78, False, (
        ("stripes", (214, 18, 32), (248, 248, 248), (214, 18, 32), (18, 18, 22), (18, 18, 22), (214, 18, 32)),
        ("solid", (20, 32, 62), (240, 198, 34), (20, 32, 62), (248, 248, 248), (20, 32, 62), (20, 32, 62)),
    )),
    (70, 331, "eng.1", "BHA", "Brighton", "Brighton & Hove", 79, 80, False, (
        ("stripes", (16, 84, 196), (248, 248, 248), (16, 84, 196), (246, 204, 24), (16, 84, 196), (16, 84, 196)),
        ("solid", (244, 204, 34), (16, 42, 98), (244, 204, 34), (16, 42, 98), (16, 42, 98), (244, 204, 34)),
    )),
    (71, 388, "eng.1", "COV", "Coventry", "Coventry City", 67, 75, False, (
        ("solid", (92, 174, 232), (248, 248, 248), (92, 174, 232), (18, 42, 96), (92, 174, 232), (92, 174, 232)),
        ("solid", (22, 26, 36), (92, 174, 232), (22, 26, 36), (248, 248, 248), (22, 26, 36), (22, 26, 36)),
    )),
    (72, 363, "eng.1", "CHE", "Chelsea", "Chelsea", 66, 85, True, None),
    (73, 368, "eng.1", "EVE", "Everton", "Everton", 75, 78, False, (
        ("solid", (16, 62, 172), (248, 248, 248), (16, 62, 172), (248, 248, 248), (248, 248, 248), (16, 62, 172)),
        ("solid", (24, 26, 34), (246, 204, 32), (24, 26, 34), (248, 248, 248), (24, 26, 34), (24, 26, 34)),
    )),
    (74, 370, "eng.1", "FUL", "Fulham", "Fulham", 72, 79, False, (
        ("solid", (248, 248, 248), (18, 18, 22), (248, 248, 248), (206, 22, 34), (18, 18, 22), (248, 248, 248)),
        ("solid", (206, 22, 34), (18, 18, 22), (206, 22, 34), (248, 248, 248), (18, 18, 22), (206, 22, 34)),
    )),
    (75, 364, "eng.1", "LIV", "Liverpool", "Liverpool", 77, 87, True, None),
    (76, 382, "eng.1", "MCI", "Man City", "Manchester City", 77, 87, True, None),
    (77, 360, "eng.1", "MUN", "Man Utd", "Manchester Utd", 75, 84, True, None),
    (78, 361, "eng.1", "NEW", "Newcastle", "Newcastle Utd", 80, 82, False, (
        ("stripes", (18, 18, 22), (248, 248, 248), (18, 18, 22), (248, 248, 248), (18, 18, 22), (18, 18, 22)),
        ("solid", (18, 118, 72), (248, 248, 248), (18, 118, 72), (242, 202, 32), (18, 118, 72), (18, 118, 72)),
    )),
    (79, 384, "eng.1", "CRY", "C. Palace", "Crystal Palace", 70, 79, False, (
        ("stripes", (20, 68, 178), (204, 22, 42), (20, 68, 178), (246, 206, 28), (20, 68, 178), (20, 68, 178)),
        ("solid", (246, 206, 28), (20, 68, 178), (246, 206, 28), (204, 22, 42), (20, 68, 178), (246, 206, 28)),
    )),
    (80, 366, "eng.1", "SUN", "Sunderland", "Sunderland", 78, 76, False, (
        ("stripes", (214, 18, 32), (248, 248, 248), (214, 18, 32), (18, 18, 22), (18, 18, 22), (214, 18, 32)),
        ("solid", (20, 36, 74), (246, 204, 28), (20, 36, 74), (248, 248, 248), (20, 36, 74), (20, 36, 74)),
    )),
    (81, 367, "eng.1", "TOT", "Tottenham", "Tottenham", 66, 82, False, (
        ("solid", (248, 248, 248), (18, 28, 68), (248, 248, 248), (18, 28, 68), (18, 28, 68), (248, 248, 248)),
        ("solid", (18, 28, 68), (126, 204, 242), (18, 28, 68), (248, 248, 248), (18, 28, 68), (18, 28, 68)),
    )),
    (82, 306, "eng.1", "HUL", "Hull City", "Hull City", 84, 75, False, (
        ("stripes", (236, 146, 18), (18, 18, 22), (236, 146, 18), (18, 18, 22), (18, 18, 22), (236, 146, 18)),
        ("solid", (245, 245, 248), (236, 146, 18), (245, 245, 248), (18, 18, 22), (18, 18, 22), (245, 245, 248)),
    )),
    (83, 373, "eng.1", "IPS", "Ipswich", "Ipswich Town", 100, 76, False, (
        ("solid", (24, 76, 188), (248, 248, 248), (24, 76, 188), (248, 248, 248), (248, 248, 248), (24, 76, 188)),
        ("solid", (24, 24, 30), (246, 178, 32), (24, 24, 30), (248, 248, 248), (24, 24, 30), (24, 24, 30)),
    )),
    (84, 357, "eng.1", "LEE", "Leeds", "Leeds United", 77, 77, False, (
        ("solid", (248, 248, 248), (20, 68, 178), (248, 248, 248), (246, 204, 28), (248, 248, 248), (248, 248, 248)),
        ("solid", (246, 204, 28), (20, 68, 178), (246, 204, 28), (20, 68, 178), (20, 68, 178), (246, 204, 28)),
    )),
    (85, 393, "eng.1", "NFO", "Nottm Forest", "Nottm Forest", 92, 80, False, (
        ("solid", (214, 18, 34), (248, 248, 248), (214, 18, 34), (248, 248, 248), (248, 248, 248), (214, 18, 34)),
        ("solid", (20, 32, 68), (214, 18, 34), (20, 32, 68), (248, 248, 248), (20, 32, 68), (20, 32, 68)),
    )),
]

# 24 EFL Championship clubs (team_idx 86..109)
CHAMP_CLUBS = [
    (86, 392, "eng.2", "BIR", "Birmingham", "Birmingham City", 67, 74, False, (
        ("solid", (18, 66, 178), (248, 248, 248), (18, 66, 178), (248, 248, 248), (248, 248, 248), (18, 66, 178)),
        ("solid", (245, 245, 248), (18, 66, 178), (245, 245, 248), (210, 24, 36), (18, 66, 178), (245, 245, 248)),
    )),
    (87, 365, "eng.2", "BLK", "Blackburn", "Blackburn Rvrs", 90, 73, False, (
        ("solid", (20, 82, 188), (248, 248, 248), (248, 248, 248), (206, 22, 34), (248, 248, 248), (20, 82, 188)),
        ("solid", (206, 22, 34), (18, 18, 22), (206, 22, 34), (248, 248, 248), (18, 18, 22), (206, 22, 34)),
    )),
    (88, 358, "eng.2", "BOL", "Bolton", "Bolton", 87, 72, False, (
        ("solid", (248, 248, 248), (20, 42, 108), (248, 248, 248), (206, 22, 34), (20, 42, 108), (248, 248, 248)),
        ("solid", (20, 42, 108), (248, 248, 248), (20, 42, 108), (206, 22, 34), (20, 42, 108), (20, 42, 108)),
    )),
    (89, 333, "eng.2", "BRC", "Bristol City", "Bristol City", 91, 73, False, (
        ("solid", (212, 20, 32), (248, 248, 248), (212, 20, 32), (248, 248, 248), (248, 248, 248), (212, 20, 32)),
        ("solid", (22, 26, 36), (246, 204, 28), (22, 26, 36), (248, 248, 248), (22, 26, 36), (22, 26, 36)),
    )),
    (90, 379, "eng.2", "BUR", "Burnley", "Burnley", 87, 76, False, (
        ("solid", (118, 20, 56), (136, 194, 236), (136, 194, 236), (248, 248, 248), (248, 248, 248), (118, 20, 56)),
        ("solid", (245, 245, 248), (118, 20, 56), (245, 245, 248), (136, 194, 236), (118, 20, 56), (245, 245, 248)),
    )),
    (91, 347, "eng.2", "CAR", "Cardiff", "Cardiff City", 101, 73, False, (
        ("solid", (18, 86, 196), (248, 248, 248), (18, 86, 196), (248, 248, 248), (248, 248, 248), (18, 86, 196)),
        ("solid", (246, 204, 28), (18, 42, 98), (246, 204, 28), (18, 42, 98), (18, 42, 98), (246, 204, 28)),
    )),
    (92, 374, "eng.2", "DER", "Derby", "Derby County", 85, 73, False, (
        ("solid", (248, 248, 248), (18, 18, 22), (248, 248, 248), (18, 18, 22), (18, 18, 22), (248, 248, 248)),
        ("solid", (22, 34, 68), (248, 248, 248), (22, 34, 68), (112, 184, 236), (22, 34, 68), (22, 34, 68)),
    )),
    (93, 372, "eng.2", "CHA", "Charlton", "Charlton Ath", 99, 72, False, (
        ("solid", (212, 20, 32), (248, 248, 248), (212, 20, 32), (248, 248, 248), (248, 248, 248), (212, 20, 32)),
        ("solid", (20, 24, 34), (212, 20, 32), (20, 24, 34), (248, 248, 248), (20, 24, 34), (20, 24, 34)),
    )),
    (94, 314, "eng.2", "LCN", "Lincoln", "Lincoln City", 92, 71, False, (
        ("stripes", (212, 18, 32), (248, 248, 248), (212, 18, 32), (18, 18, 22), (18, 18, 22), (212, 18, 32)),
        ("solid", (20, 36, 78), (248, 248, 248), (20, 36, 78), (212, 18, 32), (20, 36, 78), (20, 36, 78)),
    )),
    (95, 352, "eng.2", "WXM", "Wrexham", "Wrexham", 91, 73, False, (
        ("solid", (214, 18, 32), (248, 248, 248), (214, 18, 32), (16, 134, 64), (248, 248, 248), (214, 18, 32)),
        ("solid", (245, 245, 248), (16, 134, 64), (245, 245, 248), (214, 18, 32), (18, 18, 22), (245, 245, 248)),
    )),
    (96, 376, "eng.2", "SOU", "Southampton", "Southampton", 102, 76, False, (
        ("stripes", (214, 18, 32), (248, 248, 248), (214, 18, 32), (18, 18, 22), (18, 18, 22), (214, 18, 32)),
        ("solid", (246, 204, 28), (18, 42, 108), (246, 204, 28), (18, 42, 108), (18, 42, 108), (246, 204, 28)),
    )),
    (97, 395, "eng.2", "WAT", "Watford", "Watford", 104, 74, False, (
        ("solid", (246, 206, 20), (18, 18, 22), (246, 206, 20), (206, 22, 34), (18, 18, 22), (246, 206, 20)),
        ("solid", (20, 24, 34), (246, 206, 20), (20, 24, 34), (206, 22, 34), (20, 24, 34), (20, 24, 34)),
    )),
    (98, 369, "eng.2", "MID", "Middlesbro", "Middlesbrough", 80, 75, False, (
        ("solid", (214, 18, 34), (248, 248, 248), (214, 18, 34), (248, 248, 248), (214, 18, 34), (214, 18, 34)),
        ("solid", (20, 38, 86), (248, 248, 248), (20, 38, 86), (214, 18, 34), (20, 38, 86), (20, 38, 86)),
    )),
    (99, 391, "eng.2", "MIL", "Millwall", "Millwall", 109, 73, False, (
        ("solid", (18, 44, 118), (248, 248, 248), (18, 44, 118), (248, 248, 248), (248, 248, 248), (18, 44, 118)),
        ("solid", (245, 245, 248), (18, 44, 118), (245, 245, 248), (18, 44, 118), (18, 44, 118), (245, 245, 248)),
    )),
    (100, 381, "eng.2", "NOR", "Norwich", "Norwich City", 83, 74, False, (
        ("solid", (246, 212, 22), (16, 134, 58), (246, 212, 22), (16, 134, 58), (16, 134, 58), (246, 212, 22)),
        ("solid", (20, 36, 78), (246, 212, 22), (20, 36, 78), (16, 134, 58), (20, 36, 78), (20, 36, 78)),
    )),
    (101, 318, "eng.2", "SWA", "Swansea", "Swansea City", 91, 73, False, (
        ("solid", (248, 248, 248), (18, 18, 22), (248, 248, 248), (18, 18, 22), (248, 248, 248), (248, 248, 248)),
        ("solid", (20, 24, 34), (242, 198, 32), (20, 24, 34), (248, 248, 248), (20, 24, 34), (20, 24, 34)),
    )),
    (102, 385, "eng.2", "POR", "Portsmouth", "Portsmouth", 96, 72, False, (
        ("solid", (18, 66, 186), (248, 248, 248), (18, 66, 186), (210, 24, 34), (248, 248, 248), (210, 24, 34)),
        ("solid", (245, 245, 248), (18, 66, 186), (245, 245, 248), (210, 24, 34), (18, 66, 186), (245, 245, 248)),
    )),
    (103, 394, "eng.2", "PNE", "Preston", "Preston", 87, 73, False, (
        ("solid", (248, 248, 248), (18, 34, 78), (248, 248, 248), (18, 34, 78), (18, 34, 78), (248, 248, 248)),
        ("solid", (18, 34, 78), (246, 204, 28), (18, 34, 78), (248, 248, 248), (18, 34, 78), (18, 34, 78)),
    )),
    (104, 334, "eng.2", "QPR", "QPR", "QPR", 74, 73, False, (
        ("stripes", (20, 82, 192), (248, 248, 248), (20, 82, 192), (248, 248, 248), (248, 248, 248), (20, 82, 192)),
        ("solid", (212, 22, 36), (18, 18, 22), (212, 22, 36), (248, 248, 248), (18, 18, 22), (212, 22, 36)),
    )),
    (105, 380, "eng.2", "WOL", "Wolves", "Wolverhampton", 108, 76, False, (
        ("solid", (244, 174, 20), (18, 18, 22), (244, 174, 20), (18, 18, 22), (18, 18, 22), (244, 174, 20)),
        ("solid", (20, 22, 28), (244, 174, 20), (20, 22, 28), (248, 248, 248), (20, 22, 28), (20, 22, 28)),
    )),
    (106, 336, "eng.2", "STK", "Stoke", "Stoke City", 108, 73, False, (
        ("stripes", (214, 18, 32), (248, 248, 248), (214, 18, 32), (18, 18, 22), (248, 248, 248), (214, 18, 32)),
        ("solid", (20, 32, 68), (214, 18, 32), (20, 32, 68), (248, 248, 248), (20, 32, 68), (20, 32, 68)),
    )),
    (107, 398, "eng.2", "SHU", "Sheff. Utd", "Sheffield Utd", 84, 75, False, (
        ("stripes", (214, 18, 32), (248, 248, 248), (214, 18, 32), (18, 18, 22), (18, 18, 22), (214, 18, 32)),
        ("solid", (245, 245, 248), (214, 18, 32), (245, 245, 248), (18, 18, 22), (18, 18, 22), (245, 245, 248)),
    )),
    (108, 383, "eng.2", "WBA", "West Brom", "West Brom", 105, 74, False, (
        ("stripes", (18, 38, 96), (248, 248, 248), (18, 38, 96), (248, 248, 248), (248, 248, 248), (18, 38, 96)),
        ("solid", (246, 204, 28), (16, 128, 62), (246, 204, 28), (16, 128, 62), (16, 128, 62), (246, 204, 28)),
    )),
    (109, 371, "eng.2", "WHU", "West Ham", "West Ham", 99, 77, False, (
        ("solid", (124, 24, 54), (124, 194, 236), (124, 194, 236), (248, 248, 248), (248, 248, 248), (124, 24, 54)),
        ("solid", (245, 245, 248), (124, 24, 54), (245, 245, 248), (124, 194, 236), (124, 24, 54), (245, 245, 248)),
    )),
]

LEAGUE_LOGOS = {
    "l13": "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png",
    "englishpremleaguelogo": "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png",
    "l14": "https://a.espncdn.com/i/leaguelogos/soccer/500/24.png",
    "englishleaguelogo": "https://a.espncdn.com/i/leaguelogos/soccer/500/24.png",
    "l60": "https://a.espncdn.com/i/leaguelogos/soccer/500/25.png",
    "l61": "https://a.espncdn.com/i/leaguelogos/soccer/500/26.png",
    "l53": "https://a.espncdn.com/i/leaguelogos/soccer/500/15.png",
    "spainleaguelogo": "https://a.espncdn.com/i/leaguelogos/soccer/500/15.png",
    "l54": "https://a.espncdn.com/i/leaguelogos/soccer/500/16.png",
}


def ascii_clean(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").strip()


def parse_height_cm(disp: str) -> int:
    m = re.match(r"(\d+)'\s*(\d+)", disp or "")
    if m:
        inches = int(m.group(1)) * 12 + int(m.group(2))
        return max(162, min(204, round(inches * 2.54)))
    return 181


def download_and_normalize_png(url: str, out_path: Path, box: int = 64) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=15).read()
    src = Image.open(io.BytesIO(raw)).convert("RGBA")
    bbox = src.getbbox()
    if bbox:
        src = src.crop(bbox)
    src.thumbnail((box, box), Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", (70, 70), (0, 0, 0, 0))
    canvas.paste(src, ((70 - src.width) // 2, (70 - src.height) // 2), src)
    canvas.save(out_path)


def fetch_espn_roster(league_code: str, espn_id: int, base_ovr: int, target_size: int = 20) -> list[tuple]:
    url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{league_code}/teams/{espn_id}/roster"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read())
    athletes = data.get("athletes", [])

    parsed = []
    used_nums = set()
    for a in athletes:
        fn = ascii_clean(a.get("firstName", ""))[:16]
        ln = ascii_clean(a.get("lastName", ""))[:16]
        if not ln:
            parts = ascii_clean(a.get("displayName", "Player")).split()
            fn = parts[0][:16] if len(parts) > 1 else ""
            ln = parts[-1][:16] if parts else "Player"
        try:
            num = int(a.get("jersey") or 0)
        except ValueError:
            num = 0
        if num < 1 or num > 99 or num in used_nums:
            num = 0
        else:
            used_nums.add(num)

        pos_abbr = (a.get("position", {}).get("abbreviation") or "M").upper()
        # Group into GK, DEF, MID, FWD
        if pos_abbr in ("G", "GK"):
            grp = "GK"
        elif pos_abbr in ("D", "DF", "CB", "RB", "LB", "CD", "WB"):
            grp = "DEF"
        elif pos_abbr in ("F", "FW", "ST", "CF", "W", "RW", "LW"):
            grp = "FWD"
        else:
            grp = "MID"

        cit = a.get("citizenship", "")
        nat = COUNTRY_TO_CODE.get(cit, "ENG")
        h_cm = parse_height_cm(a.get("displayHeight", ""))
        apps = 0.0
        for cat in a.get("statistics", {}).get("splits", {}).get("categories", []):
            for st in cat.get("stats", []):
                if st.get("name") == "appearances":
                    apps = float(st.get("value", 0) or 0)

        skin = 4 if nat in DARK_NATS else (1 if nat in TAN_NATS else 0)
        hair_c = 1 if nat in {"SWE", "NOR", "DEN", "FIN", "ISL", "NED", "GER"} else 0
        parsed.append({
            "fn": fn, "ln": ln, "num": num, "nat": nat, "h_cm": h_cm,
            "grp": grp, "apps": apps, "skin": skin, "hair_s": 6, "hair_c": hair_c,
        })

    # Assign free jersey numbers to players missing one
    next_num = 1
    for p in parsed:
        if p["num"] == 0:
            while next_num in used_nums:
                next_num += 1
            p["num"] = min(99, next_num)
            used_nums.add(p["num"])

    # Sort each positional group by appearances descending (starters first!)
    gks = sorted([p for p in parsed if p["grp"] == "GK"], key=lambda x: (-x["apps"], x["num"]))
    defs = sorted([p for p in parsed if p["grp"] == "DEF"], key=lambda x: (-x["apps"], x["num"]))
    mids = sorted([p for p in parsed if p["grp"] == "MID"], key=lambda x: (-x["apps"], x["num"]))
    fwds = sorted([p for p in parsed if p["grp"] == "FWD"], key=lambda x: (-x["apps"], x["num"]))

    used_ids = set()

    def pop_from(pool: list[dict], fallback_pools: list[list[dict]]) -> dict:
        for src in [pool] + fallback_pools:
            for item in src:
                if id(item) not in used_ids:
                    used_ids.add(id(item))
                    return item
        # Ultimate fallback synthetic academy player if ESPN roster was unusually small
        return {"fn": "Alex", "ln": "Smith", "num": 40 + len(used_ids), "nat": "ENG",
                "h_cm": 180, "grp": "MID", "apps": 0.0, "skin": 0, "hair_s": 6, "hair_c": 0}

    # Build strict 4-3-3 Starting XI (slots 0..10):
    #   0: GK | 1: RB, 2: RCB, 3: LCB, 4: LB | 5: RCM, 6: CDM, 7: LCM | 8: RW, 9: ST, 10: LW
    xi_roles = ["GK", "RB", "CB", "CB", "LB", "CM", "CDM", "CM", "RW", "ST", "LW"]
    xi_pools = [
        (gks, [defs, mids, fwds]),
        (defs, [mids, fwds, gks]),
        (defs, [mids, fwds, gks]),
        (defs, [mids, fwds, gks]),
        (defs, [mids, fwds, gks]),
        (mids, [fwds, defs, gks]),
        (mids, [defs, fwds, gks]),
        (mids, [fwds, defs, gks]),
        (fwds, [mids, defs, gks]),
        (fwds, [mids, defs, gks]),
        (fwds, [mids, defs, gks]),
    ]
    squad = []
    for slot_i, (role, (pri, fb)) in enumerate(zip(xi_roles, xi_pools)):
        p = pop_from(pri, fb)
        foot = "L" if role in ("LB", "LW") else "R"
        ovr = max(67, min(86, base_ovr + (1 if p["apps"] >= 8 else 0)))
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], p["h_cm"], role, foot, ovr, p["skin"], p["hair_s"], p["hair_c"]))

    # First 5 Subs (slots 11..15): GK, CB, Wing, MID, ST
    sub_specs = [
        ("GK", gks, [defs, mids, fwds]),
        ("CB", defs, [mids, fwds, gks]),
        ("RB", defs, [fwds, mids, gks]),
        ("CM", mids, [defs, fwds, gks]),
        ("ST", fwds, [mids, defs, gks]),
    ]
    for role, pri, fb in sub_specs:
        p = pop_from(pri, fb)
        ovr = max(66, min(83, base_ovr - 2 + (1 if p["apps"] >= 5 else 0)))
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], p["h_cm"], role, "R", ovr, p["skin"], p["hair_s"], p["hair_c"]))

    # Reserves (slots 16..target_size-1) ordered by appearances
    remaining = sorted([p for p in parsed if id(p) not in used_ids], key=lambda x: (-x["apps"], x["num"]))
    grp_to_role = {"GK": "GK", "DEF": "CB", "MID": "CM", "FWD": "ST"}
    for p in remaining[: max(0, target_size - 16)]:
        role = grp_to_role[p["grp"]]
        ovr = max(65, min(80, base_ovr - 3))
        squad.append((p["fn"], p["ln"], p["num"], p["nat"], p["h_cm"], role, "R", ovr, p["skin"], p["hair_s"], p["hair_c"]))

    return squad


def main() -> None:
    CREST_DIR.mkdir(parents=True, exist_ok=True)
    LEAGUE_LOGO_DIR.mkdir(parents=True, exist_ok=True)

    all_clubs = PL_CLUBS + CHAMP_CLUBS

    # 1. Download all 44 club crests + 9 league logo targets concurrently
    print(f"[fetch_england] Downloading {len(all_clubs)} official club crests + {len(LEAGUE_LOGOS)} league logos...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = []
        for tidx, eid, *_ in all_clubs:
            url = f"https://a.espncdn.com/i/teamlogos/soccer/500/{eid}.png"
            futs.append(ex.submit(download_and_normalize_png, url, CREST_DIR / f"logo_{tidx:04d}.png", 64))
        for name, url in LEAGUE_LOGOS.items():
            futs.append(ex.submit(download_and_normalize_png, url, LEAGUE_LOGO_DIR / f"{name}.png", 64))
        for f in futs:
            f.result()
    print("[fetch_england] All crests & league logos downloaded and normalized to 70x70 RGBA!")

    # 2. Fetch live 2026/27 rosters for the 39 non-top10 English clubs concurrently
    to_fetch = [c for c in all_clubs if not c[8]]
    print(f"[fetch_england] Fetching live 2026/27 ESPN rosters for {len(to_fetch)} clubs...")
    rosters: dict[int, list[tuple]] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        fut_map = {
            ex.submit(fetch_espn_roster, c[2], c[1], c[7], 20 if c[2] == "eng.1" else 19): c[0]
            for c in to_fetch
        }
        for fut, tidx in fut_map.items():
            rosters[tidx] = fut.result()

    # 3. Write scripts/england_pl_data.py and scripts/england_champ_data.py
    def write_module(path: Path, var_name: str, clubs: list, header_doc: str) -> None:
        lines = [
            "#!/usr/bin/env python3",
            f'"""{header_doc}"""',
            "",
            "from generate_top10_26_27 import SQUADS_26_27, KIT_SPECS",
            "",
            f"{var_name}: dict[int, dict] = {{",
        ]
        for tidx, eid, lcode, abbr, short, full, rival, base_ovr, use_top10, kits in clubs:
            lines.append(f"    {tidx}: {{  # ESPN {eid}")
            lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
            lines.append(f'        "logo": ("official", {tidx}),')
            if use_top10:
                lines.append(f'        "kits": KIT_SPECS[{tidx}],')
                lines.append(f'        "players": SQUADS_26_27[{tidx}]["players"],')
            else:
                lines.append(f'        "kits": {kits!r},')
                lines.append('        "players": [')
                for pl in rosters[tidx]:
                    lines.append(f"            {pl!r},")
                lines.append("        ],")
            lines.append("    },")
        lines.append("}")
        lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")
        print(f"[fetch_england] Wrote {path} ({len(clubs)} clubs)")

    write_module(
        SCRIPTS_DIR / "england_pl_data.py",
        "PREMIER_LEAGUE_26_27",
        PL_CLUBS,
        "england_pl_data.py - Official 2026/2027 Premier League (20 clubs, team_idx 66..85).",
    )
    write_module(
        SCRIPTS_DIR / "england_champ_data.py",
        "CHAMPIONSHIP_26_27",
        CHAMP_CLUBS,
        "england_champ_data.py - Official 2026/2027 EFL Championship (24 clubs, team_idx 86..109).",
    )


if __name__ == "__main__":
    main()
