#!/usr/bin/env python3
"""
fetch_national_teams_26_27.py - Fetches live 2026/27 World Cup & International
rosters for all 39 National Teams (team_idx 430..468) from ESPN, cross-references
against our 9,504-player 2026/27 club database for exact OVRs, positions, feet,
skin tones, and hair, assigns authentic 2026 Home/Away kits + official 2026 FA
crests (logo_0430.png..logo_0468.png), and writes scripts/national_teams_data.py.
"""

import json
import re
import sys
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_england_26_27 import DARK_NATS, TAN_NATS, SCRIPTS_DIR, WORKSPACE_ROOT

# Helper kit builders
def solid_kit(c1, c2, shorts=None, socks=None):
    return ("solid", c1, c2, c1, c2, shorts or c2, socks or c1)

def stripe_kit(c1, c2, shorts=None, socks=None):
    return ("stripes", c1, c2, c1, c2, shorts or (18, 18, 22), socks or c1)

W = (248, 248, 248)
BK = (18, 18, 22)
RED = (210, 18, 34)
DRED = (146, 16, 36)
BLU = (18, 76, 192)
AZU = (20, 102, 206)
SKY = (116, 184, 238)
NVY = (16, 32, 78)
YEL = (246, 208, 24)
GLD = (224, 178, 36)
GRN = (18, 134, 62)
DGRN = (14, 96, 52)
ORG = (242, 108, 18)

# 39 National Teams (team_idx 430..468):
# (team_idx, espn_id, slug, nat_code, abbr, short, full, rival, base_ovr, kits)
NATIONAL_TEAMS = [
    (430,  202, "fifa.world",    "ARG", "ARG", "Argentina",  "Argentina",       434, 86, (stripe_kit(SKY, W, BK, W), solid_kit(NVY, SKY, NVY, NVY))),
    (431,  628, "fifa.world",    "AUS", "AUS", "Australia",  "Australia",       452, 76, (solid_kit(YEL, DGRN, DGRN, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (432,  474, "fifa.world",    "AUT", "AUT", "Austria",    "Austria",         445, 80, (solid_kit(RED, W, W, RED), solid_kit(BK, SKY, BK, BK))),
    (433,  459, "fifa.world",    "BEL", "BEL", "Belgium",    "Belgium",         447, 83, (solid_kit(DRED, GLD, DRED, DRED), solid_kit(SKY, W, W, SKY))),
    (434,  205, "fifa.world",    "BRA", "BRA", "Brazil",     "Brazil",          430, 86, (solid_kit(YEL, GRN, BLU, W), solid_kit(BLU, YEL, W, BLU))),
    (435,  462, "fifa.friendly", "BUL", "BUL", "Bulgaria",   "Bulgaria",        458, 73, (solid_kit(W, GRN, GRN, RED), solid_kit(RED, W, RED, RED))),
    (436,  656, "fifa.world",    "CMR", "CMR", "Cameroon",   "Cameroon",        462, 77, (solid_kit(GRN, RED, RED, YEL), solid_kit(YEL, GRN, GRN, YEL))),
    (437,  658, "fifa.friendly", "CHN", "CHN", "China PR",   "China PR",        450, 72, (solid_kit(RED, YEL, RED, RED), solid_kit(W, RED, W, W))),
    (438,  477, "fifa.world",    "CRO", "CRO", "Croatia",    "Croatia",         449, 82, (stripe_kit(RED, W, W, BLU), solid_kit(NVY, RED, NVY, NVY))),
    (439,  450, "fifa.world",    "CZE", "CZE", "Czech Rep.", "Czech Republic",  455, 78, (solid_kit(RED, BLU, RED, RED), solid_kit(W, RED, W, W))),
    (440,  479, "fifa.world",    "DEN", "DEN", "Denmark",    "Denmark",         464, 81, (solid_kit(RED, W, W, RED), solid_kit(W, RED, RED, W))),
    (441,  209, "fifa.world",    "ECU", "ECU", "Ecuador",    "Ecuador",         468, 80, (solid_kit(YEL, NVY, NVY, RED), solid_kit(NVY, YEL, NVY, NVY))),
    (442,  448, "fifa.world",    "ENG", "ENG", "England",    "England",         445, 86, (solid_kit(W, NVY, NVY, W), solid_kit(DRED, GLD, DRED, DRED))),
    (443,  458, "fifa.friendly", "FIN", "FIN", "Finland",    "Finland",         464, 74, (solid_kit(W, BLU, W, W), solid_kit(NVY, W, NVY, NVY))),
    (444,  478, "fifa.world",    "FRA", "FRA", "France",     "France",          442, 87, (solid_kit(NVY, GLD, W, RED), solid_kit(W, BLU, BLU, W))),
    (445,  481, "fifa.world",    "GER", "GER", "Germany",    "Germany",         447, 86, (solid_kit(W, BK, BK, W), solid_kit(DGRN, W, W, DGRN))),
    (446,  455, "fifa.world",    "GRE", "GRE", "Greece",     "Greece",          466, 78, (solid_kit(W, BLU, W, W), solid_kit(BLU, W, BLU, BLU))),
    (447,  449, "fifa.world",    "NED", "NED", "Netherlands","Netherlands",     445, 85, (solid_kit(ORG, NVY, ORG, ORG), solid_kit(NVY, ORG, NVY, NVY))),
    (448,  480, "fifa.friendly", "HUN", "HUN", "Hungary",    "Hungary",         432, 78, (solid_kit(DRED, W, W, GRN), solid_kit(W, DRED, W, W))),
    (449,  162, "fifa.world",    "ITA", "ITA", "Italy",      "Italy",           444, 84, (solid_kit(AZU, W, W, AZU), solid_kit(W, AZU, AZU, W))),
    (450,  451, "fifa.world",    "KOR", "KOR", "Korea Rep.", "South Korea",     431, 79, (solid_kit(RED, BK, RED, RED), solid_kit(BK, RED, BK, BK))),
    (451,  203, "fifa.world",    "MEX", "MEX", "Mexico",     "Mexico",          467, 80, (solid_kit(DGRN, W, W, RED), solid_kit(W, DGRN, DGRN, W))),
    (452, 2666, "fifa.world",    "NZL", "NZL", "N. Zealand", "New Zealand",     431, 73, (solid_kit(W, BK, W, W), solid_kit(BK, W, BK, BK))),
    (453,  586, "fifa.friendly", "NIR", "NIR", "N. Ireland", "Northern Ireland",457, 74, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (454,  464, "fifa.world",    "NOR", "NOR", "Norway",     "Norway",          464, 82, (solid_kit(RED, NVY, W, NVY), solid_kit(W, NVY, NVY, W))),
    (455,  471, "fifa.world",    "POL", "POL", "Poland",     "Poland",          445, 79, (solid_kit(W, RED, RED, W), solid_kit(RED, W, RED, RED))),
    (456,  482, "fifa.world",    "POR", "POR", "Portugal",   "Portugal",        463, 86, (solid_kit(DRED, GRN, GRN, DRED), solid_kit(W, BLU, BLU, W))),
    (457,  476, "fifa.world",    "IRL", "IRL", "Ireland",    "Ireland",         442, 76, (solid_kit(GRN, W, W, GRN), solid_kit(W, GRN, GRN, W))),
    (458,  473, "fifa.friendly", "ROU", "ROU", "Romania",    "Romania",         448, 76, (solid_kit(YEL, BLU, YEL, YEL), solid_kit(RED, YEL, RED, RED))),
    (459,  454, "fifa.world",    "RUS", "RUS", "Russia",     "Russia",          455, 77, (solid_kit(RED, W, W, RED), solid_kit(W, BLU, BLU, W))),
    (460,  580, "fifa.world",    "SCO", "SCO", "Scotland",   "Scotland",        442, 79, (solid_kit(NVY, W, NVY, NVY), solid_kit(W, NVY, NVY, W))),
    (461,  472, "fifa.world",    "SVN", "SVN", "Slovenia",   "Slovenia",        438, 77, (solid_kit(W, SKY, W, W), solid_kit(BLU, SKY, BLU, BLU))),
    (462,  467, "fifa.world",    "RSA", "RSA", "S. Africa",  "South Africa",    436, 74, (solid_kit(YEL, GRN, GRN, YEL), solid_kit(GRN, YEL, GRN, GRN))),
    (463,  164, "fifa.world",    "ESP", "ESP", "Spain",      "Spain",           456, 88, (solid_kit(RED, YEL, NVY, RED), solid_kit(YEL, RED, RED, YEL))),
    (464,  466, "fifa.world",    "SWE", "SWE", "Sweden",     "Sweden",          440, 81, (solid_kit(YEL, BLU, BLU, YEL), solid_kit(NVY, YEL, NVY, NVY))),
    (465,  475, "fifa.world",    "SUI", "SUI", "Switzerl.",  "Switzerland",     432, 81, (solid_kit(RED, W, W, RED), solid_kit(W, RED, W, W))),
    (466,  465, "fifa.world",    "TUR", "TUR", "Turkey",     "Turkey",          446, 81, (solid_kit(RED, W, RED, RED), solid_kit(W, RED, W, W))),
    (467,  660, "fifa.world",    "USA", "USA", "USA",        "United States",   451, 80, (solid_kit(W, NVY, NVY, W), solid_kit(NVY, RED, NVY, NVY))),
    (468,  212, "fifa.world",    "URU", "URU", "Uruguay",    "Uruguay",         430, 83, (solid_kit(SKY, BK, BK, BK), solid_kit(W, SKY, W, W))),
]


# Curated active 2026/27 national-team stars guaranteed to be included (e.g. rested in last friendly)
MARQUEE_ENSURE: dict[int, list[tuple]] = {
    430: [  # Argentina
        ("Lionel", "Messi", 10, "ARG", 170, "RW", "L", 88, 0, 6, 0),
        ("Lautaro", "Martinez", 22, "ARG", 174, "ST", "R", 90, 0, 6, 0),
        ("Cristian", "Romero", 13, "ARG", 185, "CB", "R", 87, 0, 6, 0),
        ("Rodrigo", "De Paul", 7, "ARG", 180, "CM", "R", 83, 0, 6, 0),
    ],
    432: [  # Austria
        ("Marcel", "Sabitzer", 9, "AUT", 178, "CM", "R", 85, 0, 5, 0),
        ("David", "Alaba", 8, "AUT", 180, "CB", "L", 82, 4, 6, 0),
    ],
    433: [  # Belgium
        ("Thibaut", "Courtois", 1, "BEL", 200, "GK", "L", 90, 0, 6, 0),
        ("Kevin", "De Bruyne", 7, "BEL", 181, "CM", "R", 86, 0, 6, 1),
        ("Jeremy", "Doku", 11, "BEL", 173, "LW", "R", 85, 4, 0, 0),
        ("Romelu", "Lukaku", 9, "BEL", 191, "ST", "L", 84, 4, 2, 0),
    ],
    434: [  # Brazil
        ("Alisson", "Becker", 1, "BRA", 193, "GK", "R", 89, 0, 6, 0),
        ("Marquinhos", "Correa", 4, "BRA", 183, "CB", "R", 87, 1, 6, 0),
        ("Vinicius", "Jr", 7, "BRA", 176, "LW", "R", 91, 4, 6, 0),
        ("Raphinha", "Belloli", 11, "BRA", 176, "RW", "L", 90, 1, 6, 0),
        ("Rodrygo", "Goes", 10, "BRA", 174, "ST", "R", 86, 1, 6, 0),
    ],
    436: [  # Cameroon
        ("Andre", "Onana", 24, "CMR", 190, "GK", "R", 82, 4, 6, 0),
        ("Carlos", "Baleba", 17, "CMR", 179, "CDM", "L", 83, 4, 0, 0),
        ("Frank", "Anguissa", 8, "CMR", 184, "CM", "R", 83, 4, 6, 0),
        ("Bryan", "Mbeumo", 20, "CMR", 171, "RW", "L", 85, 4, 2, 0),
    ],
    439: [  # Czech Republic
        ("Patrik", "Schick", 10, "CZE", 191, "ST", "L", 85, 0, 6, 0),
    ],
    440: [  # Denmark
        ("Andreas", "Christensen", 6, "DEN", 187, "CB", "R", 83, 0, 6, 1),
        ("Pierre-Emile", "Hojbjerg", 23, "DEN", 185, "CDM", "R", 82, 0, 6, 1),
    ],
    442: [  # England
        ("Jude", "Bellingham", 10, "ENG", 186, "CM", "R", 91, 2, 6, 0),
        ("Harry", "Kane", 9, "ENG", 188, "ST", "R", 91, 0, 6, 1),
        ("Bukayo", "Saka", 7, "ENG", 178, "RW", "L", 89, 4, 6, 0),
        ("Declan", "Rice", 4, "ENG", 188, "CDM", "R", 88, 0, 6, 0),
        ("Phil", "Foden", 11, "ENG", 171, "LW", "L", 88, 0, 6, 0),
        ("Cole", "Palmer", 20, "ENG", 185, "CAM", "L", 88, 0, 6, 1),
        ("Marc", "Guehi", 6, "ENG", 182, "CB", "R", 85, 4, 6, 0),
        ("John", "Stones", 5, "ENG", 188, "CB", "R", 85, 0, 6, 0),
        ("Myles", "Lewis-Skelly", 3, "ENG", 178, "LB", "L", 84, 4, 0, 0),
    ],
    444: [  # France
        ("Kylian", "Mbappe", 10, "FRA", 178, "ST", "R", 92, 3, 6, 0),
        ("Ousmane", "Dembele", 7, "FRA", 178, "RW", "L", 89, 4, 6, 0),
        ("William", "Saliba", 17, "FRA", 192, "CB", "R", 89, 3, 6, 0),
        ("Michael", "Olise", 11, "FRA", 184, "LW", "L", 87, 3, 0, 0),
        ("Jules", "Kounde", 5, "FRA", 180, "RB", "R", 86, 4, 5, 0),
        ("Aurelien", "Tchouameni", 8, "FRA", 188, "CDM", "R", 86, 4, 6, 0),
        ("Theo", "Hernandez", 22, "FRA", 184, "LB", "L", 86, 0, 6, 0),
    ],
    445: [  # Germany
        ("Florian", "Wirtz", 17, "GER", 177, "CAM", "R", 90, 0, 3, 1),
        ("Jamal", "Musiala", 10, "GER", 184, "CM", "R", 90, 2, 6, 0),
        ("Joshua", "Kimmich", 6, "GER", 177, "CDM", "R", 88, 0, 6, 1),
        ("Antonio", "Rudiger", 2, "GER", 190, "CB", "R", 86, 4, 6, 0),
        ("Kai", "Havertz", 7, "GER", 193, "ST", "L", 85, 0, 6, 0),
    ],
    447: [  # Netherlands
        ("Virgil", "van Dijk", 4, "NED", 195, "CB", "R", 89, 2, 5, 0),
        ("Frenkie", "de Jong", 21, "NED", 181, "CDM", "R", 87, 0, 3, 1),
        ("Cody", "Gakpo", 11, "NED", 193, "LW", "R", 85, 3, 6, 0),
        ("Ryan", "Gravenberch", 8, "NED", 190, "CM", "R", 86, 3, 6, 0),
    ],
    448: [  # Hungary
        ("Dominik", "Szoboszlai", 10, "HUN", 186, "CM", "R", 86, 0, 6, 0),
        ("Milos", "Kerkez", 11, "HUN", 180, "LB", "L", 83, 0, 6, 0),
    ],
    450: [  # South Korea
        ("Heung-Min", "Son", 7, "KOR", 183, "LW", "R", 85, 1, 6, 0),
        ("Min-Jae", "Kim", 4, "KOR", 190, "CB", "R", 85, 1, 6, 0),
        ("Kang-In", "Lee", 18, "KOR", 174, "RW", "L", 84, 1, 6, 0),
        ("In-Beom", "Hwang", 6, "KOR", 178, "CM", "R", 82, 1, 6, 0),
    ],
    454: [  # Norway
        ("Erling", "Haaland", 9, "NOR", 195, "ST", "L", 92, 0, 5, 1),
        ("Martin", "Odegaard", 10, "NOR", 178, "CM", "L", 89, 0, 3, 1),
        ("Alexander", "Sorloth", 7, "NOR", 195, "RW", "L", 84, 0, 6, 1),
    ],
    455: [  # Poland
        ("Robert", "Lewandowski", 9, "POL", 185, "ST", "R", 86, 0, 6, 0),
        ("Piotr", "Zielinski", 10, "POL", 180, "CM", "R", 83, 0, 6, 0),
    ],
    456: [  # Portugal
        ("Cristiano", "Ronaldo", 7, "POR", 188, "ST", "R", 86, 0, 6, 0),
        ("Vitinha", "Ferreira", 23, "POR", 172, "CDM", "R", 88, 0, 6, 0),
        ("Bruno", "Fernandes", 8, "POR", 179, "CM", "R", 88, 0, 6, 0),
        ("Ruben", "Dias", 4, "POR", 187, "CB", "R", 88, 0, 6, 0),
        ("Nuno", "Mendes", 19, "POR", 180, "LB", "L", 87, 3, 6, 0),
        ("Rafael", "Leao", 17, "POR", 188, "LW", "R", 86, 4, 5, 0),
        ("Bernardo", "Silva", 10, "POR", 173, "RW", "L", 86, 0, 6, 0),
    ],
    460: [  # Scotland
        ("Ben", "Doak", 17, "SCO", 172, "RW", "R", 79, 0, 6, 0),
        ("Ryan", "Christie", 11, "SCO", 178, "LW", "L", 80, 0, 6, 0),
    ],
    461: [  # Slovenia
        ("Jan", "Oblak", 1, "SVN", 188, "GK", "R", 88, 0, 6, 0),
        ("Benjamin", "Sesko", 11, "SVN", 195, "ST", "R", 84, 0, 6, 0),
    ],
    463: [  # Spain
        ("Lamine", "Yamal", 19, "ESP", 180, "RW", "L", 91, 2, 0, 0),
        ("Rodri", "Hernandez", 16, "ESP", 191, "CDM", "R", 91, 0, 6, 0),
        ("Pedri", "Gonzalez", 20, "ESP", 174, "CM", "R", 90, 0, 6, 0),
        ("Nico", "Williams", 17, "ESP", 181, "LW", "R", 86, 4, 0, 0),
        ("Dani", "Olmo", 10, "ESP", 179, "CM", "R", 86, 0, 6, 0),
        ("Pau", "Cubarsi", 4, "ESP", 184, "CB", "R", 86, 0, 6, 0),
        ("Dani", "Carvajal", 2, "ESP", 173, "RB", "R", 85, 0, 6, 0),
        ("Marc", "Cucurella", 24, "ESP", 173, "LB", "L", 85, 0, 0, 0),
    ],
    464: [  # Sweden
        ("Alexander", "Isak", 9, "SWE", 192, "ST", "R", 88, 3, 6, 0),
        ("Viktor", "Gyokeres", 17, "SWE", 189, "RW", "R", 87, 0, 6, 0),
        ("Dejan", "Kulusevski", 21, "SWE", 186, "LW", "L", 84, 0, 6, 1),
    ],
    466: [  # Turkey
        ("Hakan", "Calhanoglu", 10, "TUR", 178, "CDM", "R", 87, 1, 6, 0),
        ("Arda", "Guler", 8, "TUR", 176, "CM", "L", 85, 0, 6, 0),
        ("Kenan", "Yildiz", 19, "TUR", 185, "LW", "R", 84, 0, 6, 0),
    ],
    467: [  # United States
        ("Christian", "Pulisic", 10, "USA", 177, "LW", "R", 85, 0, 6, 0),
        ("Timothy", "Weah", 21, "USA", 183, "RW", "R", 83, 4, 6, 0),
        ("Weston", "McKennie", 8, "USA", 185, "CM", "R", 85, 3, 0, 0),
        ("Sergino", "Dest", 2, "USA", 175, "RB", "R", 84, 2, 6, 0),
        ("Antonee", "Robinson", 5, "USA", 183, "LB", "L", 83, 3, 6, 0),
        ("Tyler", "Adams", 4, "USA", 175, "CDM", "R", 81, 2, 6, 0),
    ],
    468: [  # Uruguay
        ("Federico", "Valverde", 15, "URU", 182, "CM", "R", 89, 0, 6, 0),
        ("Ronald", "Araujo", 4, "URU", 192, "CB", "R", 86, 2, 6, 0),
        ("Manuel", "Ugarte", 5, "URU", 182, "CDM", "R", 83, 0, 6, 0),
        ("Darwin", "Nunez", 9, "URU", 187, "ST", "R", 83, 0, 5, 0),
    ],
}

# Fix club-DB ASCII typos where Nordic ø was previously stripped
SPELLING_FIX = {
    "rjan": "Orjan", "Hjlund": "Hojlund", "Srensen": "Sorensen",
    "Hjbjerg": "Hojbjerg", "Srloth": "Sorloth", "stigard": "Ostigard",
}

def fix_spelling(s: str) -> str:
    return SPELLING_FIX.get(s, s)

def name_key(fn: str, ln: str) -> frozenset[str]:
    """Order-insensitive token set (handles 'Kim Min-Jae' == 'Min-Jae Kim')."""
    toks = norm_str(f"{fn} {ln}").replace("-", " ").split()
    return frozenset(toks)

TRANSLIT = str.maketrans({
    "Ø": "O", "ø": "o", "Ł": "L", "ł": "l", "Đ": "D", "đ": "d",
    "Æ": "Ae", "æ": "ae", "Œ": "Oe", "œ": "oe", "ß": "ss",
    "İ": "I", "ı": "i", "Þ": "Th", "þ": "th", "Ð": "D", "ð": "d",
})


def norm_str(s: str) -> str:
    s = s.translate(TRANSLIT)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def ascii_clean(s: str) -> str:
    s = s.translate(TRANSLIT)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_club_db_lookup():
    """Build lookup maps from our existing 494-club 2026/27 player modules for exact OVRs & appearance."""
    from generate_top10_26_27 import SQUADS_26_27 as TOP10_SQUADS
    from england_pl_data import PREMIER_LEAGUE_26_27
    from england_champ_data import CHAMPIONSHIP_26_27
    from england_l1_data import LEAGUE_ONE_26_27
    from england_l2_data import LEAGUE_TWO_26_27
    from spain_laliga_data import LALIGA_26_27
    from spain_segunda_data import SEGUNDA_26_27
    from italy_sa_data import SERIE_A_26_27
    from italy_sb_data import SERIE_B_26_27
    from france_l1_data import LIGUE1_26_27
    from france_l2_data import LIGUE2_26_27
    from germany_bl1_data import BUNDESLIGA_26_27
    from germany_bl2_data import BUNDESLIGA2_26_27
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
    from classic_world_xi_data import WORLD_XI_26_27

    all_dicts = [
        TOP10_SQUADS, WORLD_XI_26_27,
        PREMIER_LEAGUE_26_27, LALIGA_26_27, SERIE_A_26_27, LIGUE1_26_27, BUNDESLIGA_26_27,
        ROW_GLOBAL_26_27, EREDIVISIE_26_27, BELGIUM_PL_26_27, TURKEY_SL_26_27,
        BRAZIL_SA_26_27, MLS_26_27, SCOTLAND_PL_26_27, DENMARK_SL_26_27, NORWAY_EL_26_27,
        SWEDEN_AL_26_27, POLAND_EK_26_27, CZECH_FL_26_27, KOREA_KL_26_27,
        AUSTRIA_BL_26_27, SWITZERLAND_SL_26_27, IRELAND_PD_26_27, AUSTRALIA_AL_26_27,
        CHAMPIONSHIP_26_27, SEGUNDA_26_27, SERIE_B_26_27, LIGUE2_26_27, BUNDESLIGA2_26_27,
        LEAGUE_ONE_26_27, LEAGUE_TWO_26_27,
    ]
    by_full = {}       # (norm_full, nat) -> tuple
    by_full_any = {}   # norm_full -> tuple
    by_last_nat = {}   # (norm_last, nat) -> tuple
    by_nat_pool = {}   # nat -> list of tuples (sorted by ovr desc)

    for d in all_dicts:
        for _, club in d.items():
            for pl in club["players"]:
                fn, ln, kit, nat, h, pos, foot, ovr, skin, hair, hcol = pl
                nf = norm_str(f"{fn} {ln}")
                nl = norm_str(ln)
                cur = by_full.get((nf, nat))
                if not cur or ovr > cur[7]:
                    by_full[(nf, nat)] = pl
                cur2 = by_full_any.get(nf)
                if not cur2 or ovr > cur2[7]:
                    by_full_any[nf] = pl
                if nl:
                    cur3 = by_last_nat.get((nl, nat))
                    if not cur3 or ovr > cur3[7]:
                        by_last_nat[(nl, nat)] = pl
                by_nat_pool.setdefault(nat, []).append(pl)

    for nat in by_nat_pool:
        # Deduplicate by normalized full name keeping highest OVR
        dedup = {}
        for pl in by_nat_pool[nat]:
            k = norm_str(f"{pl[0]} {pl[1]}")
            if k not in dedup or pl[7] > dedup[k][7]:
                dedup[k] = pl
        by_nat_pool[nat] = sorted(dedup.values(), key=lambda x: -x[7])

    return by_full, by_full_any, by_last_nat, by_nat_pool


def split_name(full: str) -> tuple[str, str]:
    full = ascii_clean(full)
    parts = full.split()
    if not parts:
        return ("", "Player")
    if len(parts) == 1:
        return ("", parts[0][:15])
    fn = parts[0][:15]
    ln = " ".join(parts[1:])[:15]
    return (fn, ln)


def espn_pos_group(pos_abbr: str) -> str:
    p = (pos_abbr or "").upper()
    if p in ("G", "GK"):
        return "GK"
    if p in ("D", "CB", "RB", "LB", "CD", "WB", "RWB", "LWB", "DF"):
        return "DEF"
    if p in ("M", "CM", "CDM", "CAM", "DM", "AM", "LM", "RM", "MF"):
        return "MID"
    return "FWD"


def default_skin_hair(nat: str):
    skin = 4 if nat in DARK_NATS else (1 if nat in TAN_NATS else 0)
    hcol = 1 if nat in ("NOR", "SWE", "DEN", "FIN", "NED", "GER", "POL", "CZE", "AUT") else 0
    return skin, 6, hcol


def fetch_espn_nt(slug: str, espn_id: int) -> list[dict]:
    # ALWAYS prefer fifa.friendly first (live 2025/2026 call-ups, never stale 2002/2010/2014/2018 WC squads!)
    for sl in ["fifa.friendly", "uefa.nations", slug]:
        url = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{sl}/teams/{espn_id}/roster"
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            data = json.loads(urllib.request.urlopen(req, timeout=12).read())
            aths = data.get("athletes") or []
            if len(aths) >= 18:
                return aths
        except Exception:
            continue
    return []


def build_433_squad(candidates: list[tuple], target_size: int = 23) -> list[tuple]:
    """
    Arrange candidates into strict 4-3-3 slot order:
      [0..10]  GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
      [11..15] Sub GK, Sub CB, Sub Wing/FB, Sub MID, Sub ST
      [16..22] Remaining reserves by OVR descending
    Each candidate is (fn, ln, kit, nat, h, pos, foot, ovr, skin, hair, hcol, group).
    """
    pool = list(candidates)

    def pick(preferred_positions: tuple[str, ...], fallback_group: str = None, prefer_foot: str = None):
        # 1. Exact preferred position match
        matches = [c for c in pool if c[5] in preferred_positions]
        if matches:
            matches.sort(key=lambda c: (0 if (prefer_foot and c[6] == prefer_foot) else 1, -c[7]))
            chosen = matches[0]
            pool.remove(chosen)
            return chosen
        # 2. Fallback group match
        if fallback_group:
            matches = [c for c in pool if c[11] == fallback_group]
            if matches:
                matches.sort(key=lambda c: -c[7])
                chosen = matches[0]
                pool.remove(chosen)
                return chosen
        # 3. Any non-GK if possible
        non_gk = [c for c in pool if c[11] != "GK"]
        if non_gk:
            non_gk.sort(key=lambda c: -c[7])
            chosen = non_gk[0]
            pool.remove(chosen)
            return chosen
        chosen = pool.pop(0)
        return chosen

    def as_role(c, role_pos: str):
        return (c[0], c[1], c[2], c[3], c[4], role_pos, c[6], c[7], c[8], c[9], c[10])

    # Starting XI (0..10)
    gk = as_role(pick(("GK",), "GK"), "GK")
    rb = as_role(pick(("RB",), "DEF", "R"), "RB")
    lb = as_role(pick(("LB",), "DEF", "L"), "LB")
    rcb = as_role(pick(("CB",), "DEF", "R"), "CB")
    lcb = as_role(pick(("CB",), "DEF", "L"), "CB")
    cdm = as_role(pick(("CDM", "CM"), "MID"), "CDM")
    rcm = as_role(pick(("CM", "CAM", "CDM"), "MID"), "CM")
    lcm = as_role(pick(("CM", "CAM", "CDM"), "MID"), "CM")
    st = as_role(pick(("ST",), "FWD"), "ST")
    rw = as_role(pick(("RW", "LW", "ST", "CAM"), "FWD"), "RW")
    lw = as_role(pick(("LW", "RW", "ST", "CAM"), "FWD"), "LW")

    xi = [gk, rb, rcb, lcb, lb, rcm, cdm, lcm, rw, st, lw]

    # First 5 Subs (11..15): GK, CB, Wing/FB, MID, ST
    s_gk = as_role(pick(("GK",), "GK"), "GK")
    s_cb = as_role(pick(("CB", "RB", "LB"), "DEF"), "CB")
    s_wing = pick(("RW", "LW", "RB", "LB"), "DEF")
    s_wing = (s_wing[0], s_wing[1], s_wing[2], s_wing[3], s_wing[4], s_wing[5], s_wing[6], s_wing[7], s_wing[8], s_wing[9], s_wing[10])
    s_mid = pick(("CM", "CDM", "CAM"), "MID")
    s_mid = (s_mid[0], s_mid[1], s_mid[2], s_mid[3], s_mid[4], s_mid[5], s_mid[6], s_mid[7], s_mid[8], s_mid[9], s_mid[10])
    s_st = pick(("ST", "RW", "LW"), "FWD")
    s_st = (s_st[0], s_st[1], s_st[2], s_st[3], s_st[4], s_st[5], s_st[6], s_st[7], s_st[8], s_st[9], s_st[10])

    subs = [s_gk, s_cb, s_wing, s_mid, s_st]

    # Reserves (16..22): sort remaining by OVR descending (limit extra GKs to max 1 in reserves)
    pool.sort(key=lambda c: (1 if c[11] == "GK" else 0, -c[7]))
    res = []
    gk_res = 0
    for c in pool:
        if len(xi) + len(subs) + len(res) >= target_size:
            break
        if c[11] == "GK":
            if gk_res >= 1:
                continue
            gk_res += 1
        res.append((c[0], c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], c[9], c[10]))

    squad = xi + subs + res

    # Deduplicate shirt numbers cleanly (1..99)
    used_nums = set()
    final = []
    next_num = 1
    for pl in squad:
        kit = pl[2]
        if not (1 <= kit <= 99) or kit in used_nums:
            while next_num in used_nums:
                next_num += 1
            kit = next_num
        used_nums.add(kit)
        final.append((pl[0], pl[1], kit, pl[3], pl[4], pl[5], pl[6], pl[7], pl[8], pl[9], pl[10]))
    return final


def main() -> None:
    print("[fetch_nt] Loading 9,504-player 2026/27 club DB lookup...")
    by_full, by_full_any, by_last_nat, by_nat_pool = load_club_db_lookup()
    print(f"[fetch_nt] Indexed {len(by_full)} club players across {len(by_nat_pool)} nationalities.")

    print("[fetch_nt] Fetching live 2026/27 squads for all 39 National Teams from ESPN...")
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {
            ex.submit(fetch_espn_nt, slug, eid): (tidx, eid, nat, base_ovr)
            for tidx, eid, slug, nat, abbr, short, full, rival, base_ovr, kits in NATIONAL_TEAMS
        }
        raw_rosters = {info[0]: fut.result() for fut, info in futs.items()}

    squads = {}
    for tidx, eid, slug, nat, abbr, short, full, rival, base_ovr, kits in NATIONAL_TEAMS:
        aths = raw_rosters[tidx]
        cands = []
        seen_keys = set()

        # 1. Pre-seed guaranteed active 2026/27 marquee stars first (prevents duplicates & ensures exact OVR/pos)
        for pl in MARQUEE_ENSURE.get(tidx, []):
            fn, ln, kit, pnat, h_cm, h_pos, foot, ovr, skin, hair, hcol = pl
            k = name_key(fn, ln)
            seen_keys.add(k)
            c_grp = "GK" if h_pos == "GK" else ("DEF" if h_pos in ("RB", "CB", "LB") else ("MID" if h_pos in ("CDM", "CM", "CAM") else "FWD"))
            cands.append((fn, ln, kit, nat, h_cm, h_pos, foot, ovr, skin, hair, hcol, c_grp))

        # 2. Add ESPN live 2026 international call-ups, enriched with exact club DB ratings/positions
        for a in aths:
            disp = a.get("displayName") or a.get("fullName") or ""
            if not disp:
                continue
            fn_raw, ln_raw = split_name(disp)
            fn_raw, ln_raw = fix_spelling(fn_raw), fix_spelling(ln_raw)
            k = name_key(fn_raw, ln_raw)
            if not k or k in seen_keys:
                continue
            seen_keys.add(k)
            nf = norm_str(disp)

            jersey_raw = a.get("jersey")
            try:
                kit = int(jersey_raw) if jersey_raw and str(jersey_raw).isdigit() else 0
            except Exception:
                kit = 0
            pos_abbr = (a.get("position") or {}).get("abbreviation", "M")
            grp = espn_pos_group(pos_abbr)

            h_cm = 182 if grp != "GK" else 190
            h_in = a.get("height")
            if isinstance(h_in, (int, float)) and 55 <= h_in <= 85:
                h_cm = int(round(h_in * 2.54))

            nl = norm_str(ln_raw)
            # Match against club DB (also check swapped Korean order)
            swapped_nf = norm_str(f"{ln_raw} {fn_raw}")
            hit = by_full.get((nf, nat)) or by_full.get((swapped_nf, nat)) or by_full_any.get(nf) or by_full_any.get(swapped_nf)
            if not hit and nl and len(nl) >= 5:
                cand_hit = by_last_nat.get((nl, nat))
                if cand_hit and fn_raw and cand_hit[0] and norm_str(cand_hit[0])[0:1] == norm_str(fn_raw)[0:1]:
                    hit = cand_hit

            if hit:
                h_fn, h_ln, h_kit, _, h_h, h_pos, h_foot, h_ovr, h_skin, h_hair, h_hcol = hit
                h_fn, h_ln = fix_spelling(h_fn), fix_spelling(h_ln)
                use_kit = kit if (1 <= kit <= 99) else h_kit
                c_grp = "GK" if h_pos == "GK" else ("DEF" if h_pos in ("RB", "CB", "LB") else ("MID" if h_pos in ("CDM", "CM", "CAM") else "FWD"))
                cands.append((h_fn, h_ln, use_kit, nat, h_h, h_pos, h_foot, h_ovr, h_skin, h_hair, h_hcol, c_grp))
            else:
                skin, hair, hcol = default_skin_hair(nat)
                default_pos = {"GK": "GK", "DEF": "CB", "MID": "CM", "FWD": "ST"}[grp]
                ovr = max(68, min(84, base_ovr - 2))
                cands.append((fn_raw, ln_raw, kit, nat, h_cm, default_pos, "R", ovr, skin, hair, hcol, grp))

        # 3. Only pad from by_nat_pool if ESPN roster had < 23 players (zero foreign leakage!)
        if len(cands) < 23:
            for pl in by_nat_pool.get(nat, []):
                fn_c, ln_c = fix_spelling(pl[0]), fix_spelling(pl[1])
                k = name_key(fn_c, ln_c)
                if k in seen_keys:
                    continue
                seen_keys.add(k)
                h_pos = pl[5]
                c_grp = "GK" if h_pos == "GK" else ("DEF" if h_pos in ("RB", "CB", "LB") else ("MID" if h_pos in ("CDM", "CM", "CAM") else "FWD"))
                cands.append((fn_c, ln_c, pl[2], nat, pl[4], h_pos, pl[6], pl[7], pl[8], pl[9], pl[10], c_grp))
                if len(cands) >= 23:
                    break

        squads[tidx] = build_433_squad(cands, target_size=23)

    out_path = SCRIPTS_DIR / "national_teams_data.py"
    lines = [
        "#!/usr/bin/env python3",
        '"""national_teams_data.py - Official 2026/2027 World Cup & International squads (39 nations, team_idx 430..468)."""',
        "",
        "NATIONAL_TEAMS_26_27: dict[int, dict] = {",
    ]
    for tidx, eid, slug, nat, abbr, short, full, rival, base_ovr, kits in NATIONAL_TEAMS:
        lines.append(f"    {tidx}: {{  # ESPN {eid} ({nat})")
        lines.append(f'        "abbr": {abbr!r}, "short": {short!r}, "full": {full!r}, "rival": {rival},')
        lines.append(f'        "logo": ("official", {tidx}),')
        lines.append(f'        "kits": {kits!r},')
        lines.append('        "players": [')
        for pl in squads[tidx]:
            lines.append(f"            {pl!r},")
        lines.append("        ],")
        lines.append("    },")
    lines.extend(["}", ""])
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"[fetch_nt] Wrote {out_path} ({len(NATIONAL_TEAMS)} national teams, {sum(len(v) for v in squads.values())} players)")


if __name__ == "__main__":
    main()
