#!/usr/bin/env python3
"""
generate_top10_26_27.py - Populates data_26_27/rosters_26_27.json and
data_26_27/gfx_custom/kits/ with 2026/2027 squads, ratings, appearances,
and Home/Away kits for the Top 10 European giants.

Strict Squad Slot Order (Formation 1 = 4-3-3):
  Starting XI (Slots 0..10):
    0: Main GK   (0x31=0x00, 0x32=0x00)
    1: RB        (0x31=0x03, 0x32=0x03)
    2: RCB       (0x31=0x04, 0x32=0x05)
    3: LCB       (0x31=0x06, 0x32=0x05)
    4: LB        (0x31=0x07, 0x32=0x07)
    5: RCM       (0x31=0x10, 0x32=0x11)
    6: CDM/CM    (0x31=0x11, 0x32=0x11)
    7: LCM       (0x31=0x12, 0x32=0x11)
    8: RW        (0x31=0x0e, 0x32=0x0e)
    9: ST        (0x31=0x1e, 0x32=0x1e)
   10: LW        (0x31=0x14, 0x32=0x14)

  First 5 Substitutes (Slots 11..15, 0x31=0x20):
   11: Sub GK
   12: Sub CB
   13: Sub RB/LB or RW/LW
   14: Sub MID
   15: Sub ST

  Reserves (Slots 16+, 0x31=0x21):
   Ordered by relevance while preserving natural position codes (0x32).

Appearance & Faces:
  - face_id = None (0xFFFF) so no mismatched 2010 card portraits appear.
  - ea_id   = 900000 + player_idx so no mismatched 2010 star 3D heads load.
  - skin_tone (0..4), hair_style (0..6), hair_color (0..1) set per player.
"""

import csv
import json
import sys
from pathlib import Path
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_gfx import decode_a2i6_image, get_entry_bytes, read_archive_entries

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = WORKSPACE_ROOT / "data_26_27"
LOGOS_DAT = WORKSPACE_ROOT / "extracted" / "data" / "DATA" / "logos.dat"

NAT = {
    "ENG": 14, "ESP": 45, "FRA": 18, "GER": 21, "ITA": 27, "BRA": 54, "ARG": 52,
    "POR": 38, "NED": 34, "BEL": 7, "CRO": 10, "URU": 60, "COL": 56, "NOR": 36,
    "SWE": 46, "DEN": 13, "SUI": 47, "AUT": 4, "POL": 37, "UKR": 49, "TUR": 48,
    "MAR": 129, "EGY": 111, "SEN": 136, "CIV": 108, "CMR": 103, "GHA": 117,
    "ECU": 57, "CAN": 70, "USA": 95, "JPN": 163, "KOR": 167, "GEO": 20,
    "HUN": 23, "GRE": 22, "SRB": 51, "RUS": 40, "ALG": 97, "UZB": 191,
    "NIR": 35, "ARM": 3, "SCO": 42, "CZE": 12,
    "WAL": 50, "IRL": 25, "AUS": 195, "NZL": 198, "NGA": 133, "JAM": 82,
    "ISL": 24, "FIN": 17, "SVK": 43, "SVN": 44, "BIH": 8, "ROU": 39,
    "BUL": 9, "PAR": 58, "CHI": 55, "MEX": 83, "RSA": 140, "COD": 110,
    "MLI": 126, "ALB": 1, "ISR": 26, "VEN": 61, "PER": 59, "CRC": 72, "CHN": 155,
}

# Exact 4-3-3 Starting XI (0x31, 0x32) codes for slots 0..10
STARTER_SLOTS_433 = [
    (0x00, 0x00),  # 0: GK
    (0x03, 0x03),  # 1: RB
    (0x04, 0x05),  # 2: RCB
    (0x06, 0x05),  # 3: LCB
    (0x07, 0x07),  # 4: LB
    (0x10, 0x11),  # 5: RCM
    (0x11, 0x11),  # 6: CM/CDM
    (0x12, 0x11),  # 7: LCM
    (0x0E, 0x0E),  # 8: RW
    (0x1E, 0x1E),  # 9: ST
    (0x14, 0x14),  # 10: LW
]

# Natural position byte (0x32) for bench/reserve role tags
NATURAL_POS_MAP = {
    "GK":  ("GK",  0x00),
    "RB":  ("DEF", 0x03),
    "CB":  ("DEF", 0x05),
    "LB":  ("DEF", 0x07),
    "CDM": ("MID", 0x0B),
    "CM":  ("MID", 0x11),
    "CAM": ("MID", 0x17),
    "RW":  ("FWD", 0x0E),
    "LW":  ("FWD", 0x14),
    "ST":  ("FWD", 0x1E),
}

# Hair styles (0x2C): 0=afro, 1=alice, 2=bald, 3=fringe, 4=mullet, 5=pony, 6=short
# Skin tones  (0x2D): 0=light, 1=tan/olive, 2=medium, 3=dark brown, 4=deep dark


def make_stats(pos_cat: str, ovr: int) -> dict[str, int]:
    o = max(65, min(95, ovr))
    if pos_cat == "GK":
        return {
            "pace": 45, "acceleration": 48, "shot_power": 58, "finishing": 25,
            "long_shots": 25, "passing": 72, "crossing": 35, "dribbling": 38,
            "tackling": 25, "marking": 25, "strength": 76, "stamina": 52,
            "ball_control": 45, "agility": 64, "aggression": 62,
            "gk_diving": o, "gk_handling": o - 1, "gk_reflexes": min(96, o + 1),
        }
    if pos_cat == "DEF":
        return {
            "pace": min(92, o - 4), "acceleration": min(92, o - 5),
            "shot_power": 72, "finishing": 54, "long_shots": 60,
            "passing": min(90, o - 5), "crossing": min(88, o - 7),
            "dribbling": min(86, o - 9), "tackling": min(94, o + 2),
            "marking": min(94, o + 2), "strength": min(94, o + 1),
            "stamina": min(92, o - 2), "ball_control": min(88, o - 6),
            "agility": min(86, o - 8), "aggression": min(92, o),
            "gk_diving": 15, "gk_handling": 15, "gk_reflexes": 15,
        }
    if pos_cat == "MID":
        return {
            "pace": min(92, o - 4), "acceleration": min(93, o - 3),
            "shot_power": min(92, o - 4), "finishing": min(90, o - 7),
            "long_shots": min(92, o - 3), "passing": min(95, o + 2),
            "crossing": min(92, o - 2), "dribbling": min(95, o + 1),
            "tackling": min(88, o - 8), "marking": min(86, o - 10),
            "strength": min(88, o - 7), "stamina": min(94, o + 1),
            "ball_control": min(95, o + 2), "agility": min(93, o - 1),
            "aggression": min(88, o - 5),
            "gk_diving": 15, "gk_handling": 15, "gk_reflexes": 15,
        }
    return {
        "pace": min(96, o + 2), "acceleration": min(96, o + 2),
        "shot_power": min(94, o), "finishing": min(95, o + 2),
        "long_shots": min(92, o - 3), "passing": min(90, o - 6),
        "crossing": min(88, o - 7), "dribbling": min(95, o + 1),
        "tackling": 42, "marking": 40, "strength": min(92, o - 6),
        "stamina": min(91, o - 4), "ball_control": min(95, o + 1),
        "agility": min(94, o), "aggression": 72,
        "gk_diving": 15, "gk_handling": 15, "gk_reflexes": 15,
    }


# Format: (first, last, num, nat, height_cm, role, foot, ovr, skin_tone, hair_style, hair_color)
# Exact order per team:
#   [0..10]  Starting XI: GK, RB, RCB, LCB, LB, RCM, CDM/CM, LCM, RW, ST, LW
#   [11..15] First 5 Subs: GK, CB, Wing(RB/LB/RW/LW), MID, ST
#   [16+]    Reserves ordered by relevance with exact role
SQUADS_26_27: dict[int, dict] = {
    284: {  # Real Madrid
        "name": "Real Madrid",
        "players": [
            # Starting XI (0..10): GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
            ("Thibaut", "Courtois", 1, "BEL", 200, "GK", "L", 90, 0, 6, 0),
            ("Trent", "Alexander-Arnold", 12, "ENG", 180, "RB", "R", 87, 2, 0, 0),
            ("Ibrahima", "Konate", 16, "FRA", 194, "CB", "R", 86, 4, 6, 0),
            ("Dean", "Huijsen", 4, "ESP", 197, "CB", "R", 84, 0, 3, 1),
            ("Marc", "Cucurella", 17, "ESP", 173, "LB", "L", 85, 0, 0, 0),
            ("Federico", "Valverde", 8, "URU", 182, "CM", "R", 89, 0, 6, 0),
            ("Aurelien", "Tchouameni", 14, "FRA", 188, "CDM", "R", 86, 4, 6, 0),
            ("Jude", "Bellingham", 5, "ENG", 186, "CM", "R", 91, 2, 6, 0),
            ("Rodrygo", "Goes", 11, "BRA", 174, "RW", "R", 86, 2, 6, 0),
            ("Kylian", "Mbappe", 10, "FRA", 178, "ST", "R", 92, 3, 6, 0),
            ("Vinicius", "Jr", 7, "BRA", 176, "LW", "R", 91, 4, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Andriy", "Lunin", 13, "UKR", 191, "GK", "R", 82, 0, 6, 1),
            ("Eder", "Militao", 3, "BRA", 186, "CB", "R", 86, 3, 6, 0),
            ("Denzel", "Dumfries", 24, "NED", 188, "RB", "R", 84, 4, 6, 0),
            ("Arda", "Guler", 15, "TUR", 175, "CAM", "L", 84, 0, 3, 0),
            ("Endrick", "Felipe", 9, "BRA", 173, "ST", "L", 82, 3, 6, 0),
            # Reserves (16+)
            ("Antonio", "Rudiger", 22, "GER", 190, "CB", "R", 86, 4, 2, 0),
            ("Eduardo", "Camavinga", 6, "FRA", 182, "CM", "L", 85, 4, 0, 0),
            ("Bernardo", "Silva", 20, "POR", 173, "CAM", "L", 86, 1, 6, 0),
            ("Brahim", "Diaz", 21, "MAR", 171, "RW", "R", 83, 1, 6, 0),
            ("Ferland", "Mendy", 23, "FRA", 180, "LB", "L", 83, 4, 6, 0),
            ("Raul", "Asencio", 2, "ESP", 184, "CB", "R", 81, 0, 6, 0),
            ("Alvaro", "Carreras", 18, "ESP", 186, "LB", "L", 81, 0, 6, 0),
            ("Yan", "Diomande", 25, "CIV", 180, "LW", "R", 78, 4, 6, 0),
        ],
    },
    275: {  # Barcelona
        "name": "Barcelona",
        "players": [
            # Starting XI (0..10): GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
            ("Joan", "Garcia", 1, "ESP", 191, "GK", "R", 85, 0, 6, 0),
            ("Jules", "Kounde", 23, "FRA", 180, "RB", "R", 86, 4, 0, 0),
            ("Pau", "Cubarsi", 5, "ESP", 184, "CB", "R", 86, 0, 6, 0),
            ("Eric", "Garcia", 24, "ESP", 182, "CB", "R", 83, 0, 6, 0),
            ("Alejandro", "Balde", 3, "ESP", 175, "LB", "L", 84, 3, 6, 0),
            ("Pedri", "Gonzalez", 8, "ESP", 174, "CM", "R", 90, 0, 6, 0),
            ("Rodri", "Hernandez", 16, "ESP", 191, "CDM", "R", 91, 0, 6, 0),
            ("Dani", "Olmo", 20, "ESP", 179, "CAM", "R", 86, 0, 6, 0),
            ("Lamine", "Yamal", 10, "ESP", 180, "RW", "L", 91, 2, 0, 0),
            ("Raphinha", "Belloli", 11, "BRA", 176, "ST", "L", 90, 1, 6, 0),
            ("Anthony", "Gordon", 17, "ENG", 183, "LW", "R", 85, 0, 3, 1),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Wojciech", "Szczesny", 13, "POL", 195, "GK", "R", 83, 0, 6, 0),
            ("Andreas", "Christensen", 15, "DEN", 187, "CB", "R", 83, 0, 6, 1),
            ("Joao", "Cancelo", 2, "POR", 182, "RB", "R", 84, 1, 6, 0),
            ("Frenkie", "de Jong", 21, "NED", 181, "CDM", "R", 87, 0, 3, 1),
            ("Gabriel", "Jesus", 9, "BRA", 175, "ST", "R", 84, 2, 6, 0),
            # Reserves (16+)
            ("Gavi", "Paez", 6, "ESP", 173, "CM", "R", 85, 0, 3, 0),
            ("Karim", "Adeyemi", 14, "GER", 180, "LW", "L", 83, 3, 0, 0),
            ("Fermin", "Lopez", 7, "ESP", 174, "CM", "R", 84, 0, 6, 0),
            ("Roony", "Bardghji", 19, "SWE", 173, "RW", "L", 79, 1, 6, 0),
            ("Marc", "Bernal", 22, "ESP", 191, "CDM", "L", 80, 0, 6, 0),
            ("Gerard", "Martin", 18, "ESP", 186, "LB", "L", 78, 0, 6, 0),
            ("Dominik", "Livakovic", 25, "CRO", 188, "GK", "R", 82, 0, 6, 0),
        ],
    },
    66: {  # Arsenal
        "name": "Arsenal",
        "players": [
            # Starting XI (0..10)
            ("David", "Raya", 1, "ESP", 183, "GK", "R", 87, 0, 6, 0),
            ("Jurrien", "Timber", 12, "NED", 179, "RB", "R", 85, 3, 6, 0),
            ("William", "Saliba", 2, "FRA", 192, "CB", "R", 89, 3, 6, 0),
            ("Gabriel", "Magalhaes", 6, "BRA", 190, "CB", "L", 88, 2, 6, 0),
            ("Piero", "Hincapie", 5, "ECU", 184, "LB", "L", 84, 2, 6, 0),
            ("Martin", "Odegaard", 8, "NOR", 178, "CM", "L", 89, 0, 3, 1),
            ("Martin", "Zubimendi", 36, "ESP", 181, "CDM", "R", 86, 0, 6, 0),
            ("Declan", "Rice", 41, "ENG", 188, "CM", "R", 88, 0, 6, 0),
            ("Bukayo", "Saka", 7, "ENG", 178, "RW", "L", 89, 4, 6, 0),
            ("Viktor", "Gyokeres", 14, "SWE", 187, "ST", "R", 87, 0, 6, 1),
            ("Eberechi", "Eze", 10, "ENG", 178, "LW", "R", 85, 4, 0, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Kepa", "Arrizabalaga", 13, "ESP", 188, "GK", "R", 81, 0, 6, 0),
            ("Riccardo", "Calafiori", 33, "ITA", 188, "CB", "L", 83, 0, 1, 0),
            ("Ben", "White", 4, "ENG", 186, "RB", "R", 84, 1, 6, 0),
            ("Bruno", "Guimaraes", 39, "BRA", 182, "CM", "R", 87, 1, 6, 0),
            ("Kai", "Havertz", 29, "GER", 193, "ST", "L", 84, 0, 3, 0),
            # Reserves (16+)
            ("Ezri", "Konsa", 15, "ENG", 183, "CB", "R", 83, 3, 6, 0),
            ("Mikel", "Merino", 23, "ESP", 189, "CM", "L", 83, 0, 6, 0),
            ("Noni", "Madueke", 20, "ENG", 182, "RW", "L", 82, 4, 6, 0),
            ("Cristhian", "Mosquera", 3, "ESP", 191, "CB", "R", 81, 3, 6, 0),
            ("Christos", "Tzolis", 17, "GRE", 179, "LW", "R", 80, 0, 6, 0),
            ("Illan", "Meslier", 30, "FRA", 197, "GK", "L", 79, 0, 6, 1),
        ],
    },
    76: {  # Manchester City
        "name": "Manchester City",
        "players": [
            # Starting XI (0..10): GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
            ("Gianluigi", "Donnarumma", 1, "ITA", 196, "GK", "R", 89, 0, 6, 0),
            ("Rico", "Lewis", 82, "ENG", 169, "RB", "R", 82, 2, 0, 0),
            ("Ruben", "Dias", 3, "POR", 187, "CB", "R", 88, 0, 6, 0),
            ("Marc", "Guehi", 6, "ENG", 182, "CB", "R", 85, 4, 6, 0),
            ("Josko", "Gvardiol", 24, "CRO", 185, "LB", "L", 86, 0, 6, 0),
            ("Enzo", "Fernandez", 17, "ARG", 178, "CM", "R", 86, 0, 6, 0),
            ("Mateo", "Kovacic", 8, "CRO", 177, "CDM", "R", 84, 0, 6, 0),
            ("Phil", "Foden", 47, "ENG", 171, "CM", "L", 88, 0, 6, 0),
            ("Iliman", "Ndiaye", 7, "SEN", 180, "RW", "R", 83, 3, 6, 0),
            ("Erling", "Haaland", 9, "NOR", 195, "ST", "L", 92, 0, 5, 1),
            ("Jeremy", "Doku", 11, "BEL", 173, "LW", "R", 85, 4, 0, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Geronimo", "Rulli", 28, "ARG", 189, "GK", "R", 81, 0, 6, 0),
            ("Abdukodir", "Khusanov", 45, "UZB", 186, "CB", "R", 81, 1, 6, 0),
            ("Rayan", "Ait-Nouri", 21, "ALG", 180, "LB", "L", 83, 1, 6, 0),
            ("Elliot", "Anderson", 5, "ENG", 179, "CM", "R", 81, 0, 6, 0),
            ("Antoine", "Semenyo", 42, "GHA", 185, "ST", "R", 82, 4, 6, 0),
            # Reserves (16+)
            ("Rayan", "Cherki", 10, "FRA", 177, "RW", "L", 83, 1, 6, 0),
            ("Matheus", "Nunes", 27, "POR", 183, "RB", "R", 81, 1, 6, 0),
            ("Nico", "O'Reilly", 33, "ENG", 188, "CM", "L", 80, 2, 6, 0),
            ("Vitor", "Reis", 22, "BRA", 186, "CB", "R", 78, 1, 6, 0),
            ("Ayyoub", "Bouaddi", 32, "FRA", 186, "CM", "R", 77, 1, 0, 0),
            ("Marcus", "Bettinelli", 13, "ENG", 194, "GK", "R", 75, 0, 6, 0),
        ],
    },
    75: {  # Liverpool
        "name": "Liverpool",
        "players": [
            # Starting XI (0..10)
            ("Alisson", "Becker", 1, "BRA", 193, "GK", "R", 89, 0, 6, 0),
            ("Jeremie", "Frimpong", 30, "NED", 172, "RB", "R", 85, 4, 0, 0),
            ("Ronald", "Araujo", 33, "URU", 188, "CB", "R", 86, 2, 6, 0),
            ("Virgil", "van Dijk", 4, "NED", 195, "CB", "R", 89, 2, 5, 0),
            ("Milos", "Kerkez", 6, "HUN", 180, "LB", "L", 83, 0, 6, 0),
            ("Florian", "Wirtz", 7, "GER", 177, "CAM", "R", 90, 0, 3, 1),
            ("Ryan", "Gravenberch", 38, "NED", 190, "CDM", "R", 85, 3, 6, 0),
            ("Alexis", "Mac Allister", 10, "ARG", 176, "CM", "R", 87, 0, 6, 0),
            ("Dominik", "Szoboszlai", 8, "HUN", 186, "RW", "R", 85, 0, 3, 0),
            ("Alexander", "Isak", 9, "SWE", 192, "ST", "R", 88, 3, 6, 0),
            ("Cody", "Gakpo", 18, "NED", 193, "LW", "R", 85, 3, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Giorgi", "Mamardashvili", 25, "GEO", 197, "GK", "L", 85, 0, 6, 0),
            ("Joe", "Gomez", 2, "ENG", 188, "CB", "R", 81, 3, 6, 0),
            ("Bradley", "Barcola", 29, "FRA", 186, "LW", "R", 85, 3, 6, 0),
            ("Wataru", "Endo", 3, "JPN", 178, "CDM", "R", 80, 1, 6, 0),
            ("Hugo", "Ekitike", 22, "FRA", 189, "ST", "R", 83, 3, 0, 0),
            # Reserves (16+)
            ("Conor", "Bradley", 12, "NIR", 181, "RB", "R", 81, 0, 6, 0),
            ("Federico", "Chiesa", 14, "ITA", 175, "RW", "R", 82, 0, 6, 0),
            ("Kostas", "Tsimikas", 21, "GRE", 179, "LB", "L", 79, 0, 6, 0),
            ("Jeremy", "Jacquet", 5, "FRA", 188, "CB", "R", 78, 4, 6, 0),
            ("Vitezslav", "Jaros", 56, "CZE", 190, "GK", "R", 75, 0, 6, 1),
            ("Trey", "Nyoni", 42, "ENG", 178, "CM", "R", 74, 4, 6, 0),
        ],
    },
    72: {  # Chelsea
        "name": "Chelsea",
        "players": [
            # Starting XI (0..10)
            ("Emiliano", "Martinez", 1, "ARG", 195, "GK", "R", 87, 0, 6, 0),
            ("Reece", "James", 24, "ENG", 180, "RB", "R", 85, 3, 6, 0),
            ("Wesley", "Fofana", 3, "FRA", 190, "CB", "R", 83, 3, 6, 0),
            ("Levi", "Colwill", 6, "ENG", 187, "CB", "L", 83, 3, 6, 0),
            ("Jorrel", "Hato", 21, "NED", 182, "LB", "L", 81, 3, 6, 0),
            ("Cole", "Palmer", 10, "ENG", 189, "CAM", "L", 88, 0, 3, 1),
            ("Moises", "Caicedo", 25, "ECU", 178, "CDM", "R", 86, 3, 6, 0),
            ("Morgan", "Rogers", 17, "ENG", 187, "CM", "R", 83, 2, 6, 0),
            ("Estevao", "Willian", 41, "BRA", 176, "RW", "L", 82, 2, 6, 0),
            ("Joao", "Pedro", 9, "BRA", 182, "ST", "R", 83, 2, 6, 0),
            ("Pedro", "Neto", 7, "POR", 173, "LW", "L", 84, 1, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Mike", "Penders", 39, "BEL", 200, "GK", "R", 77, 0, 6, 1),
            ("Maxence", "Lacroix", 5, "FRA", 190, "CB", "R", 82, 3, 6, 0),
            ("Malo", "Gusto", 27, "FRA", 179, "RB", "R", 82, 3, 6, 0),
            ("Romeo", "Lavia", 45, "BEL", 181, "CDM", "R", 81, 4, 6, 0),
            ("Emanuel", "Emegha", 22, "NED", 195, "ST", "R", 79, 4, 6, 0),
            # Reserves (16+)
            ("Jamie", "Gittens", 11, "ENG", 177, "LW", "R", 81, 3, 0, 0),
            ("Geovany", "Quenda", 23, "POR", 172, "RW", "L", 80, 4, 6, 0),
            ("Valentin", "Barco", 4, "ARG", 172, "LB", "L", 79, 0, 3, 1),
            ("Jordan", "Henderson", 14, "ENG", 182, "CM", "R", 79, 0, 6, 0),
            ("Aaron", "Anselmino", 30, "ARG", 186, "CB", "R", 77, 0, 6, 0),
            ("Josh", "Acheampong", 34, "ENG", 185, "RB", "R", 76, 4, 6, 0),
            ("Gaga", "Slonina", 44, "USA", 193, "GK", "R", 75, 0, 6, 0),
        ],
    },
    77: {  # Manchester United
        "name": "Manchester Utd",
        "players": [
            # Starting XI (0..10)
            ("Senne", "Lammens", 1, "BEL", 193, "GK", "R", 81, 0, 6, 1),
            ("Diogo", "Dalot", 2, "POR", 183, "RB", "R", 83, 1, 6, 0),
            ("Matthijs", "de Ligt", 4, "NED", 189, "CB", "R", 85, 0, 6, 1),
            ("Lisandro", "Martinez", 6, "ARG", 175, "CB", "L", 84, 1, 6, 0),
            ("Patrick", "Dorgu", 13, "DEN", 187, "LB", "L", 80, 4, 6, 0),
            ("Kobbie", "Mainoo", 37, "ENG", 175, "CM", "R", 83, 4, 6, 0),
            ("Carlos", "Baleba", 20, "CMR", 179, "CDM", "L", 82, 4, 6, 0),
            ("Bruno", "Fernandes", 8, "POR", 179, "CAM", "R", 88, 1, 6, 0),
            ("Bryan", "Mbeumo", 19, "CMR", 171, "RW", "L", 84, 4, 2, 0),
            ("Benjamin", "Sesko", 11, "SRB", 195, "ST", "R", 84, 0, 6, 0),
            ("Matheus", "Cunha", 10, "BRA", 184, "LW", "R", 84, 2, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Karl", "Darlow", 12, "ENG", 190, "GK", "R", 75, 0, 6, 0),
            ("Leny", "Yoro", 15, "FRA", 190, "CB", "R", 82, 3, 0, 0),
            ("Noussair", "Mazraoui", 3, "MAR", 183, "RB", "R", 83, 1, 6, 0),
            ("Youri", "Tielemans", 18, "BEL", 176, "CM", "R", 83, 2, 6, 0),
            ("Marcus", "Rashford", 9, "ENG", 185, "ST", "R", 82, 3, 6, 0),
            # Reserves (16+)
            ("Manuel", "Ugarte", 25, "URU", 182, "CDM", "R", 82, 1, 6, 0),
            ("Amad", "Diallo", 16, "CIV", 173, "RW", "L", 82, 4, 6, 0),
            ("Luke", "Shaw", 23, "ENG", 185, "LB", "L", 81, 0, 6, 0),
            ("Harry", "Maguire", 5, "ENG", 194, "CB", "R", 80, 0, 6, 0),
            ("Mason", "Mount", 7, "ENG", 181, "CAM", "R", 80, 0, 6, 0),
            ("Joshua", "Zirkzee", 14, "NED", 193, "ST", "R", 80, 3, 0, 0),
            ("Andrey", "Santos", 17, "BRA", 180, "CM", "R", 79, 2, 6, 0),
            ("Tom", "Heaton", 22, "ENG", 188, "GK", "R", 74, 0, 6, 0),
        ],
    },
    156: {  # Bayern Munich
        "name": "Bayern Munchen",
        "players": [
            # Starting XI (0..10)
            ("Manuel", "Neuer", 1, "GER", 193, "GK", "R", 86, 0, 6, 1),
            ("Konrad", "Laimer", 27, "AUT", 180, "RB", "R", 83, 0, 3, 1),
            ("Dayot", "Upamecano", 2, "FRA", 186, "CB", "R", 85, 4, 6, 0),
            ("Jonathan", "Tah", 4, "GER", 195, "CB", "R", 86, 3, 6, 0),
            ("Alphonso", "Davies", 19, "CAN", 183, "LB", "L", 85, 4, 6, 0),
            ("Joshua", "Kimmich", 6, "GER", 177, "CM", "R", 88, 0, 6, 1),
            ("Aleksandar", "Pavlovic", 45, "GER", 188, "CDM", "R", 83, 0, 6, 0),
            ("Jamal", "Musiala", 10, "GER", 184, "CAM", "R", 90, 2, 6, 0),
            ("Michael", "Olise", 17, "FRA", 184, "RW", "L", 87, 3, 0, 0),
            ("Harry", "Kane", 9, "ENG", 188, "ST", "R", 91, 0, 6, 1),
            ("Luis", "Diaz", 14, "COL", 178, "LW", "R", 86, 2, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Jonas", "Urbig", 40, "GER", 189, "GK", "R", 79, 0, 6, 1),
            ("Min-Jae", "Kim", 3, "KOR", 190, "CB", "R", 84, 1, 6, 0),
            ("Sacha", "Boey", 23, "FRA", 178, "RB", "R", 80, 4, 0, 0),
            ("Tom", "Bischof", 8, "GER", 176, "CM", "L", 80, 0, 3, 1),
            ("Serge", "Gnabry", 7, "GER", 176, "ST", "R", 82, 3, 0, 0),
            # Reserves (16+)
            ("Hiroki", "Ito", 21, "JPN", 188, "LB", "L", 81, 1, 6, 0),
            ("Ismael", "Saibari", 34, "MAR", 185, "CAM", "R", 81, 1, 6, 0),
            ("Sven", "Ulreich", 26, "GER", 192, "GK", "R", 77, 0, 6, 0),
        ],
    },
    123: {  # PSG
        "name": "PSG",
        "players": [
            # Starting XI (0..10)
            ("Matvey", "Safonov", 39, "RUS", 192, "GK", "R", 83, 0, 6, 1),
            ("Achraf", "Hakimi", 2, "MAR", 181, "RB", "R", 88, 1, 6, 0),
            ("Marquinhos", "Correa", 5, "BRA", 183, "CB", "R", 87, 1, 6, 0),
            ("Willian", "Pacho", 51, "ECU", 187, "CB", "L", 84, 4, 6, 0),
            ("Nuno", "Mendes", 25, "POR", 180, "LB", "L", 86, 3, 6, 0),
            ("Joao", "Neves", 87, "POR", 174, "CM", "R", 86, 0, 6, 0),
            ("Vitinha", "Ferreira", 17, "POR", 172, "CDM", "R", 88, 0, 6, 0),
            ("Warren", "Zaire-Emery", 33, "FRA", 178, "CM", "R", 85, 2, 6, 0),
            ("Ousmane", "Dembele", 10, "FRA", 178, "RW", "L", 89, 4, 6, 0),
            ("Ferran", "Torres", 9, "ESP", 184, "ST", "R", 83, 0, 6, 0),
            ("Khvicha", "Kvaratskhelia", 7, "GEO", 183, "LW", "R", 88, 0, 3, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Alessandro", "Longoni", 16, "ITA", 190, "GK", "R", 76, 0, 6, 0),
            ("Illia", "Zabarnyi", 6, "UKR", 189, "CB", "R", 83, 0, 6, 1),
            ("Lucas", "Hernandez", 21, "FRA", 184, "LB", "L", 83, 0, 6, 0),
            ("Fabian", "Ruiz", 8, "ESP", 189, "CM", "L", 85, 0, 6, 0),
            ("Desire", "Doue", 14, "FRA", 181, "RW", "R", 84, 3, 6, 0),
            # Reserves (16+)
            ("Maghnes", "Akliouche", 11, "FRA", 183, "RW", "L", 82, 1, 6, 0),
            ("Lucas", "Beraldo", 4, "BRA", 186, "CB", "L", 81, 0, 6, 0),
            ("Lucas", "Digne", 12, "FRA", 178, "LB", "L", 80, 0, 6, 1),
            ("Mika", "Godts", 22, "BEL", 176, "LW", "R", 79, 0, 3, 1),
            ("Senny", "Mayulu", 24, "FRA", 183, "CM", "R", 78, 4, 6, 0),
        ],
    },
    195: {  # Inter Milan
        "name": "Inter",
        "players": [
            # Starting XI (0..10)
            ("Josep", "Martinez", 1, "ESP", 191, "GK", "R", 82, 0, 6, 0),
            ("Benjamin", "Pavard", 28, "FRA", 186, "RB", "R", 84, 0, 3, 0),
            ("Manuel", "Akanji", 25, "SUI", 188, "CB", "R", 85, 4, 6, 0),
            ("Alessandro", "Bastoni", 95, "ITA", 190, "CB", "L", 88, 0, 6, 0),
            ("Federico", "Dimarco", 32, "ITA", 175, "LB", "L", 86, 0, 6, 1),
            ("Nicolo", "Barella", 23, "ITA", 175, "CM", "R", 88, 0, 6, 0),
            ("Hakan", "Calhanoglu", 20, "TUR", 178, "CDM", "R", 87, 1, 6, 0),
            ("Piotr", "Zielinski", 7, "POL", 180, "CM", "R", 83, 0, 6, 0),
            ("Henrikh", "Mkhitaryan", 22, "ARM", 177, "RW", "R", 81, 1, 6, 0),
            ("Lautaro", "Martinez", 10, "ARG", 174, "ST", "R", 90, 1, 6, 0),
            ("Marcus", "Thuram", 9, "FRA", 192, "LW", "R", 86, 4, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Ivan", "Provedel", 49, "ITA", 194, "GK", "R", 82, 0, 6, 0),
            ("John", "Stones", 6, "ENG", 188, "CB", "R", 85, 0, 6, 0),
            ("Carlos", "Augusto", 30, "BRA", 184, "LB", "L", 82, 1, 6, 0),
            ("Curtis", "Jones", 21, "ENG", 185, "CM", "R", 82, 2, 0, 0),
            ("Francesco", "Esposito", 94, "ITA", 189, "ST", "R", 80, 0, 6, 0),
            # Reserves (16+)
            ("Yann", "Bisseck", 31, "GER", 196, "CB", "R", 82, 4, 6, 0),
            ("Petar", "Sucic", 8, "CRO", 183, "CM", "R", 80, 0, 6, 0),
            ("Andy", "Diouf", 17, "FRA", 187, "CM", "L", 79, 4, 6, 0),
            ("Aleksandar", "Stankovic", 5, "SRB", 185, "CDM", "R", 77, 0, 6, 0),
            ("Raffaele", "Di Gennaro", 12, "ITA", 188, "GK", "R", 74, 0, 6, 0),
        ],
    },
}

# 2026/27 Kit Designs: (pattern, primary, secondary, sleeve, trim, shorts, socks)
KIT_SPECS: dict[int, tuple[tuple, tuple]] = {
    284: (
        ("solid", (245, 245, 248), (212, 175, 55), (245, 245, 248), (28, 28, 35), (245, 245, 248), (245, 245, 248)),
        ("solid", (18, 26, 62), (212, 175, 55), (18, 26, 62), (245, 245, 248), (18, 26, 62), (18, 26, 62)),
    ),
    275: (
        ("barca_26_home", (18, 46, 146), (176, 14, 56), (18, 46, 146), (16, 22, 54), (16, 22, 54), (16, 22, 54)),
        ("barca_26_away", (20, 18, 24), (86, 36, 168), (20, 18, 24), (226, 184, 114), (82, 34, 158), (20, 20, 22)),
    ),
    66: (
        ("solid", (208, 12, 28), (248, 248, 248), (248, 248, 248), (16, 36, 92), (248, 248, 248), (208, 12, 28)),
        ("solid", (16, 32, 84), (235, 198, 45), (16, 32, 84), (248, 248, 248), (16, 32, 84), (16, 32, 84)),
    ),
    76: (
        ("solid", (108, 171, 221), (248, 248, 248), (108, 171, 221), (18, 32, 68), (248, 248, 248), (108, 171, 221)),
        ("solid", (20, 22, 28), (108, 171, 221), (20, 22, 28), (248, 248, 248), (20, 22, 28), (20, 22, 28)),
    ),
    75: (
        ("solid", (200, 16, 36), (248, 248, 248), (200, 16, 36), (248, 248, 248), (200, 16, 36), (200, 16, 36)),
        ("solid", (242, 236, 220), (14, 92, 64), (242, 236, 220), (200, 16, 36), (14, 92, 64), (242, 236, 220)),
    ),
    72: (
        ("solid", (12, 64, 178), (248, 248, 248), (12, 64, 178), (248, 248, 248), (12, 64, 178), (248, 248, 248)),
        ("solid", (242, 244, 248), (12, 64, 178), (242, 244, 248), (200, 24, 36), (12, 64, 178), (242, 244, 248)),
    ),
    77: (
        ("solid", (214, 16, 24), (248, 248, 248), (214, 16, 24), (18, 18, 20), (248, 248, 248), (18, 18, 20)),
        ("solid", (244, 244, 248), (18, 18, 22), (244, 244, 248), (214, 16, 24), (18, 18, 22), (244, 244, 248)),
    ),
    156: (
        ("solid", (218, 12, 34), (248, 248, 248), (218, 12, 34), (248, 248, 248), (218, 12, 34), (218, 12, 34)),
        ("solid", (245, 245, 248), (218, 12, 34), (245, 245, 248), (24, 24, 28), (245, 245, 248), (245, 245, 248)),
    ),
    123: (
        ("hechter", (14, 28, 72), (212, 20, 38), (14, 28, 72), (248, 248, 248), (14, 28, 72), (14, 28, 72)),
        ("solid", (246, 246, 248), (14, 28, 72), (246, 246, 248), (212, 20, 38), (246, 246, 248), (246, 246, 248)),
    ),
    195: (
        ("inter_26_home", (18, 86, 206), (16, 18, 24), (16, 18, 24), (236, 194, 48), (16, 18, 24), (18, 86, 206)),
        ("inter_26_away", (246, 246, 248), (224, 228, 236), (246, 246, 248), (22, 34, 78), (246, 246, 248), (246, 246, 248)),
    ),
}


def render_kit_texture(spec: tuple, crest: Image.Image | None) -> Image.Image:
    pattern, primary, secondary, sleeve, trim, shorts, socks = spec
    img = Image.new("RGB", (128, 128), (0, 0, 0))
    draw = ImageDraw.Draw(img)

    draw.rectangle([25, 0, 70, 127], fill=primary)
    draw.rectangle([10, 82, 25, 127], fill=primary)
    draw.rectangle([70, 82, 86, 127], fill=primary)

    if pattern == "stripes":
        for x in range(25, 71, 8):
            draw.rectangle([x, 0, min(x + 3, 70), 127], fill=secondary)
    elif pattern == "milan_26":
        # Authentic 2026/27 Puma AC Milan Home Kit:
        # Wide center red stripe (x=43..52), two wide black stripes (33..42, 53..62), red outer edges
        draw.rectangle([10, 82, 25, 127], fill=primary)
        draw.rectangle([70, 82, 86, 127], fill=primary)
        draw.rectangle([25, 0, 70, 127], fill=primary)
        draw.rectangle([33, 0, 42, 127], fill=secondary)
        draw.rectangle([53, 0, 62, 127], fill=secondary)
        # Side wrap black seam on lower sides
        draw.rectangle([10, 82, 14, 127], fill=secondary)
        draw.rectangle([82, 82, 86, 127], fill=secondary)
    elif pattern == "barca_26_home":
        # Authentic 2026/27 Nike FC Barcelona Home Kit:
        # Multi-tone Blaugrana vertical stripes (royal blue, deep blue, garnet, crimson)
        stripe_cols = [
            (24, 92, 194), (18, 44, 136), (156, 14, 52), (188, 18, 62),
            (148, 12, 50), (20, 48, 142), (24, 96, 198), (18, 44, 136),
            (184, 18, 60), (150, 12, 50), (20, 48, 142), (24, 92, 194),
        ]
        # Fill torso (x=25..70) + side panels (x=10..25, 70..86) with crisp multi-tone stripes
        for i, col in enumerate(stripe_cols):
            x0 = 25 + i * 4
            if x0 <= 70:
                draw.rectangle([x0, 0, min(x0 + 3, 70), 127], fill=col)
        for sx0, sx1 in [(10, 24), (71, 86)]:
            for x in range(sx0, sx1 + 1, 4):
                col = stripe_cols[((x - sx0) // 4) % len(stripe_cols)]
                draw.rectangle([x, 82, min(x + 3, sx1), 127], fill=col)
        # Striped Blaugrana sleeves (horizontal bands along sleeve UV) + deep navy cuffs
        for sy in range(40, 82, 6):
            scol = (176, 16, 56) if ((sy - 40) // 6) % 2 == 0 else (20, 52, 152)
            draw.rectangle([0, sy, 25, min(sy + 5, 81)], fill=scol)
            draw.rectangle([70, sy, 95, min(sy + 5, 81)], fill=scol)
        draw.rectangle([0, 40, 3, 82], fill=trim)     # deep navy cuffs
        draw.rectangle([92, 40, 95, 82], fill=trim)
        # Deep navy collar
        draw.ellipse([39, 60, 56, 69], fill=trim, outline=(10, 14, 36))
        # Golden yellow circular Spotify emblem on center chest (x=42..53, y=85..96)
        gold = (244, 196, 18)
        draw.ellipse([42, 85, 53, 96], fill=gold)
        draw.line([(44, 89), (51, 89)], fill=(18, 44, 136), width=1)
        draw.line([(45, 91), (50, 91)], fill=(156, 14, 52), width=1)
        draw.line([(46, 93), (49, 93)], fill=(18, 44, 136), width=1)
        # Subtle golden Nike swoosh on right chest (x=34..39, y=76..78)
        draw.line([(34, 77), (36, 78), (40, 76)], fill=gold, width=1)
        # Deep midnight navy shorts & socks with subtle gold accents
        draw.rectangle([96, 0, 115, 127], fill=shorts)
        draw.rectangle([116, 0, 127, 127], fill=socks)
        draw.rectangle([116, 60, 127, 61], fill=gold)
        if crest is not None:
            mini = crest.resize((9, 9), Image.Resampling.LANCZOS)
            img.paste(mini, (55, 73), mini)
            mini_s = crest.resize((7, 7), Image.Resampling.LANCZOS)
            img.paste(mini_s, (104, 18), mini_s)
        return img
    elif pattern == "barca_26_away":
        # Authentic 2026/27 FC Barcelona Away Kit (Black -> Royal Purple Kobe Mamba gradient!)
        blk = primary       # (20, 18, 24)
        purp = secondary    # (86, 36, 168)
        gold = trim         # (226, 184, 114)
        # Front torso gradient (y=64 shoulders black -> y=127 hem royal purple)
        for y in range(64, 128):
            # Stay jet black on upper chest (y=64..92), smooth gradient to purple (y=92..127)
            t = max(0.0, min(1.0, (y - 90) / 35.0))
            t = t * t * (3.0 - 2.0 * t)
            c = (
                int(blk[0] * (1 - t) + purp[0] * t),
                int(blk[1] * (1 - t) + purp[1] * t),
                int(blk[2] * (1 - t) + purp[2] * t),
            )
            draw.line([(25, y), (70, y)], fill=c)
            if y >= 82:
                draw.line([(10, y), (25, y)], fill=c)
                draw.line([(70, y), (86, y)], fill=c)
        # Back torso gradient mirrored (y=63 shoulders black -> y=0 lower back royal purple)
        for y in range(0, 64):
            t = max(0.0, min(1.0, (37 - y) / 35.0))
            t = t * t * (3.0 - 2.0 * t)
            c = (
                int(blk[0] * (1 - t) + purp[0] * t),
                int(blk[1] * (1 - t) + purp[1] * t),
                int(blk[2] * (1 - t) + purp[2] * t),
            )
            draw.line([(25, y), (70, y)], fill=c)
        # Jet black sleeves & crew collar
        draw.rectangle([0, 40, 26, 82], fill=blk)
        draw.rectangle([69, 40, 95, 82], fill=blk)
        draw.ellipse([39, 60, 56, 69], fill=(14, 12, 18), outline=(42, 26, 72))
        # Metallic pale-gold circular Spotify emblem on center chest
        draw.ellipse([42, 85, 53, 96], fill=gold)
        draw.line([(44, 89), (51, 89)], fill=blk, width=1)
        draw.line([(45, 91), (50, 91)], fill=blk, width=1)
        draw.line([(46, 93), (49, 93)], fill=blk, width=1)
        # Small purple/gold Kobe Sheath emblem on right chest (x=35..39, y=74..79)
        draw.polygon([(35, 75), (39, 75), (37, 79)], fill=(178, 108, 224))
        # Vibrant royal purple shorts with thin black side trim + jet black socks
        draw.rectangle([96, 0, 115, 127], fill=shorts)
        draw.rectangle([96, 39, 115, 40], fill=blk)
        draw.rectangle([96, 88, 115, 89], fill=blk)
        draw.rectangle([116, 0, 127, 127], fill=socks)
        draw.rectangle([116, 58, 127, 60], fill=(46, 46, 54))
        if crest is not None:
            # Tint crest subtly purple-metallic to match the away kit badge!
            mini = crest.resize((9, 9), Image.Resampling.LANCZOS).convert("RGBA")
            img.paste(mini, (55, 73), mini)
            mini_s = crest.resize((7, 7), Image.Resampling.LANCZOS).convert("RGBA")
            img.paste(mini_s, (104, 18), mini_s)
        return img
    elif pattern == "inter_26_home":
        # Authentic 2026/27 Inter Milan Home Kit:
        # Bold Nerazzurri royal blue & jet black vertical stripes, striped sleeves, gold accents,
        # black shorts, and vibrant Inter royal blue socks!
        blu, blk, gold = primary, secondary, trim
        draw.rectangle([25, 0, 70, 127], fill=blu)
        draw.rectangle([10, 82, 25, 127], fill=blu)
        draw.rectangle([70, 82, 86, 127], fill=blu)
        # Bold wide Nerazzurri stripes (center royal blue x=44..51, flanked by wide black x=35..43 & 52..60, blue outer)
        draw.rectangle([35, 0, 43, 127], fill=blk)
        draw.rectangle([52, 0, 60, 127], fill=blk)
        draw.rectangle([25, 0, 27, 127], fill=blk)
        draw.rectangle([68, 0, 70, 127], fill=blk)
        draw.rectangle([10, 82, 16, 127], fill=blk)
        draw.rectangle([80, 82, 86, 127], fill=blk)
        # Black sleeves with bold royal blue stripe + black cuff
        draw.rectangle([0, 40, 26, 82], fill=blk)
        draw.rectangle([69, 40, 95, 82], fill=blk)
        draw.rectangle([4, 52, 25, 68], fill=blu)
        draw.rectangle([70, 52, 91, 68], fill=blu)
        draw.rectangle([0, 40, 3, 82], fill=blk)
        draw.rectangle([92, 40, 95, 82], fill=blk)
        # Black crew collar with subtle blue trim
        draw.ellipse([39, 60, 56, 69], fill=blk, outline=blu)
        # Gold Nike Swoosh on right chest + crisp gold 'betsson.sport' sponsor lines
        draw.line([(34, 77), (36, 78), (40, 76)], fill=gold, width=1)
        draw.rectangle([35, 88, 60, 90], fill=gold)
        draw.rectangle([39, 92, 56, 93], fill=(224, 182, 42))
        # Jet black shorts + vibrant Inter royal blue socks with black/gold top band
        draw.rectangle([96, 0, 115, 127], fill=shorts)
        draw.rectangle([96, 39, 115, 40], fill=blu)
        draw.rectangle([96, 88, 115, 89], fill=blu)
        draw.rectangle([116, 0, 127, 127], fill=socks)
        draw.rectangle([116, 58, 127, 60], fill=blk)
        draw.rectangle([116, 61, 127, 62], fill=gold)
        if crest is not None:
            mini = crest.resize((9, 9), Image.Resampling.LANCZOS)
            img.paste(mini, (55, 73), mini)
            mini_s = crest.resize((7, 7), Image.Resampling.LANCZOS)
            img.paste(mini_s, (104, 18), mini_s)
        return img
    elif pattern == "inter_26_away":
        # Authentic 2026/27 Inter Milan Away Kit:
        # Crisp white with subtle light-silver geometric triangle weave, deep navy collar/cuffs/sponsor,
        # crisp white shorts & white socks with deep navy top band!
        wht, sil, nvy = primary, secondary, trim
        draw.rectangle([25, 0, 70, 127], fill=wht)
        draw.rectangle([10, 82, 25, 127], fill=wht)
        draw.rectangle([70, 82, 86, 127], fill=wht)
        # Subtle geometric triangle/diamond tonal pattern across torso
        for ty in range(0, 128, 8):
            for tx in range(25, 70, 8):
                draw.polygon([(tx, ty), (tx + 7, ty), (tx, ty + 7)], fill=sil)
        # White sleeves with subtle silver tone & deep navy cuff band
        draw.rectangle([0, 40, 26, 82], fill=wht)
        draw.rectangle([69, 40, 95, 82], fill=wht)
        draw.rectangle([0, 40, 3, 82], fill=nvy)
        draw.rectangle([92, 40, 95, 82], fill=nvy)
        # Deep navy crew collar
        draw.ellipse([39, 60, 56, 69], fill=wht, outline=nvy)
        # Deep navy Nike Swoosh + 'QATAR AIRWAYS' sponsor lines
        draw.line([(34, 77), (36, 78), (40, 76)], fill=nvy, width=1)
        draw.rectangle([36, 88, 59, 90], fill=nvy)
        draw.rectangle([38, 92, 57, 93], fill=(42, 56, 102))
        # Crisp white shorts & socks with deep navy top band
        draw.rectangle([96, 0, 115, 127], fill=shorts)
        draw.rectangle([116, 0, 127, 127], fill=socks)
        draw.rectangle([116, 58, 127, 60], fill=nvy)
        if crest is not None:
            mini = crest.resize((9, 9), Image.Resampling.LANCZOS)
            img.paste(mini, (55, 73), mini)
            mini_s = crest.resize((7, 7), Image.Resampling.LANCZOS)
            img.paste(mini_s, (104, 18), mini_s)
        return img
    elif pattern == "hechter":
        draw.rectangle([42, 0, 53, 127], fill=secondary)
        draw.rectangle([40, 0, 41, 127], fill=trim)
        draw.rectangle([54, 0, 55, 127], fill=trim)

    draw.rectangle([0, 40, 26, 82], fill=sleeve)
    draw.rectangle([69, 40, 95, 82], fill=sleeve)
    draw.rectangle([0, 40, 2, 82], fill=trim)
    draw.rectangle([93, 40, 95, 82], fill=trim)
    if pattern == "milan_26":
        # Black crew collar with crisp red trim + crisp white Emirates chest sponsor accent
        draw.ellipse([39, 60, 56, 69], fill=secondary, outline=trim)
        # Subtle crisp white sponsor mark on front chest (y=88..94, centered x=47.5)
        draw.rectangle([35, 88, 60, 90], fill=(246, 246, 248))
        draw.rectangle([38, 92, 57, 93], fill=(235, 235, 240))
        # Crisp white shorts (no heavy dark bars!) + white socks with red/black top band
        draw.rectangle([96, 0, 115, 127], fill=shorts)
        draw.rectangle([116, 0, 127, 127], fill=socks)
        draw.rectangle([116, 58, 127, 59], fill=trim)
        draw.rectangle([116, 60, 127, 61], fill=secondary)
        if crest is not None:
            mini = crest.resize((9, 9), Image.Resampling.LANCZOS)
            img.paste(mini, (54, 73), mini)
            # Small crest on white shorts leg too!
            mini_s = crest.resize((7, 7), Image.Resampling.LANCZOS)
            img.paste(mini_s, (104, 18), mini_s)
        return img
    draw.ellipse([39, 60, 56, 69], fill=trim, outline=secondary)

    draw.rectangle([96, 0, 115, 127], fill=shorts)
    draw.rectangle([96, 39, 115, 41], fill=trim)
    draw.rectangle([96, 87, 115, 89], fill=trim)

    draw.rectangle([116, 0, 127, 127], fill=socks)
    draw.rectangle([116, 58, 127, 60], fill=trim)
    draw.rectangle([116, 64, 127, 66], fill=secondary)

    if crest is not None:
        mini = crest.resize((9, 9), Image.Resampling.LANCZOS)
        img.paste(mini, (56, 73), mini)
    return img


def main() -> None:
    team_slots: dict[int, list[int]] = {}
    with (DATA_DIR / "teams_base.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            team_slots[int(row["team_idx"])] = [int(x) for x in row["player_indices"].split()]

    player_edits = []
    squad_updates = []

    for tidx, club in SQUADS_26_27.items():
        base_slots = team_slots[tidx]
        roster = club["players"][: len(base_slots)]

        squad_entries = []
        for slot_i, (fn, ln, num, nat_code, h_cm, role, foot, ovr, skin, hair_s, hair_c) in enumerate(roster):
            pidx = base_slots[slot_i]
            pos_cat, nat_pos = NATURAL_POS_MAP[role]

            if slot_i < 11:
                pos_primary, pos_secondary = STARTER_SLOTS_433[slot_i]
            elif slot_i < 16:
                pos_primary = 0x20  # Substitute (first 5 subs)
                pos_secondary = nat_pos
            else:
                pos_primary = 0x21  # Reserve
                pos_secondary = nat_pos

            player_edits.append({
                "player_idx": pidx,
                "face_id": None,             # 0xFFFF -> clean generic card (no 2010 mismatch)
                "ea_id": 900000 + pidx,      # non-colliding ID -> generic 3D head (no 2010 star mismatch)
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

        squad_updates.append({
            "team_idx": tidx,
            "formation": 1,  # 4-3-3 matching STARTER_SLOTS_433 exactly
            "players": squad_entries,
        })

    out_json = DATA_DIR / "rosters_26_27.json"
    payload = {
        "_schema_notes": {
            "description": "FIFA 26 (2026/2027) Top 10 European Giants — Ordered 4-3-3 Lineups + Clean Generic Appearances",
            "clubs_updated": [c["name"] for c in SQUADS_26_27.values()],
            "total_players_updated": len(player_edits),
        },
        "team_renames": [],
        "player_edits": player_edits,
        "squad_updates": squad_updates,
    }
    out_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    kits_out = DATA_DIR / "gfx_custom" / "kits"
    kits_out.mkdir(parents=True, exist_ok=True)
    _, logo_offs, logo_payload = read_archive_entries(LOGOS_DAT)

    kit_count = 0
    for tidx, (home_spec, away_spec) in KIT_SPECS.items():
        raw_logo = get_entry_bytes(logo_offs, logo_payload, tidx)
        crest = decode_a2i6_image(raw_logo) if raw_logo else None
        render_kit_texture(home_spec, crest).save(kits_out / f"kit_{tidx * 2:04d}.png")
        render_kit_texture(away_spec, crest).save(kits_out / f"kit_{tidx * 2 + 1:04d}.png")
        kit_count += 2

    print(f"[generate_top10] Wrote {len(player_edits)} players across {len(squad_updates)} clubs -> {out_json}")
    print(f"[generate_top10] Generated {kit_count} Home/Away kit PNGs -> {kits_out}")


if __name__ == "__main__":
    main()
