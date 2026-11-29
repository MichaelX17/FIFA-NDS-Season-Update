#!/usr/bin/env python3
"""
classic_world_xi_data.py - All-Time Legends Classic XI (team_idx 531) and
2026/2027 FIFA World XI featuring Rodri (team_idx 532).

Strict 4-3-3 Squad Slot Order:
  [0..10]  Starting XI: GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
  [11..15] First 5 Subs: GK, CB, Wing, MID, ST
  [16+]    Reserves ordered by relevance
"""

CLASSIC_XI_26_27: dict[int, dict] = {
    531: {
        "abbr": "CXI", "short": "Classic XI", "full": "Classic XI", "rival": 532,
        "logo": ("keep", 531),
        "kits": (
            ("solid", (20, 22, 28), (222, 184, 58), (20, 22, 28), (248, 248, 248), (20, 22, 28), (20, 22, 28)),
            ("solid", (245, 245, 248), (222, 184, 58), (245, 245, 248), (20, 22, 28), (245, 245, 248), (245, 245, 248)),
        ),
        "players": [
            # Starting XI (0..10): GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
            ("Gianluigi", "Buffon", 1, "ITA", 192, "GK", "R", 93, 0, 6, 0),
            ("Marcos", "Cafu", 2, "BRA", 176, "RB", "R", 92, 2, 6, 0),
            ("Paolo", "Maldini", 3, "ITA", 186, "CB", "L", 94, 0, 1, 0),
            ("Franz", "Beckenbauer", 5, "GER", 181, "CB", "R", 94, 0, 3, 0),
            ("Roberto", "Carlos", 6, "BRA", 168, "LB", "L", 92, 2, 2, 0),
            ("Xavi", "Hernandez", 8, "ESP", 170, "CM", "R", 93, 0, 6, 0),
            ("Andrea", "Pirlo", 21, "ITA", 177, "CDM", "R", 92, 0, 1, 0),
            ("Zinedine", "Zidane", 10, "FRA", 185, "CAM", "R", 95, 0, 2, 0),
            ("Ronaldinho", "Gaucho", 11, "BRA", 181, "RW", "R", 94, 2, 5, 0),
            ("Edson", "Pele", 9, "BRA", 173, "ST", "R", 95, 4, 6, 0),
            ("Diego", "Maradona", 7, "ARG", 165, "LW", "L", 95, 0, 0, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Iker", "Casillas", 13, "ESP", 185, "GK", "L", 92, 0, 6, 0),
            ("Carles", "Puyol", 4, "ESP", 178, "CB", "R", 92, 0, 1, 0),
            ("Philipp", "Lahm", 16, "GER", 170, "RB", "R", 91, 0, 6, 0),
            ("Andres", "Iniesta", 18, "ESP", 171, "CM", "R", 93, 0, 6, 0),
            ("Ronaldo", "Nazario", 19, "BRA", 183, "ST", "R", 95, 2, 2, 0),
            # Reserves (16..21)
            ("Johan", "Cruyff", 14, "NED", 180, "CAM", "R", 94, 0, 3, 0),
            ("Thierry", "Henry", 12, "FRA", 188, "ST", "R", 93, 4, 2, 0),
            ("Fabio", "Cannavaro", 15, "ITA", 176, "CB", "R", 92, 0, 2, 0),
            ("Steven", "Gerrard", 17, "ENG", 183, "CM", "R", 91, 0, 6, 0),
            ("Frank", "Lampard", 20, "ENG", 184, "CM", "R", 91, 0, 6, 0),
            ("Lev", "Yashin", 22, "RUS", 189, "GK", "R", 93, 0, 6, 0),
        ],
    },
}

WORLD_XI_26_27: dict[int, dict] = {
    532: {
        "abbr": "WXI", "short": "World XI", "full": "World XI", "rival": 531,
        "logo": ("keep", 532),
        "kits": (
            ("solid", (246, 246, 248), (18, 66, 178), (246, 246, 248), (222, 184, 58), (18, 66, 178), (246, 246, 248)),
            ("solid", (16, 36, 98), (222, 184, 58), (16, 36, 98), (246, 246, 248), (16, 36, 98), (16, 36, 98)),
        ),
        "players": [
            # Starting XI (0..10): GK, RB, RCB, LCB, LB, RCM, CDM, LCM, RW, ST, LW
            ("Thibaut", "Courtois", 1, "BEL", 200, "GK", "L", 90, 0, 6, 0),
            ("Achraf", "Hakimi", 2, "MAR", 181, "RB", "R", 88, 1, 6, 0),
            ("William", "Saliba", 3, "FRA", 192, "CB", "R", 89, 3, 6, 0),
            ("Virgil", "van Dijk", 4, "NED", 195, "CB", "R", 89, 2, 5, 0),
            ("Nuno", "Mendes", 5, "POR", 180, "LB", "L", 87, 3, 6, 0),
            ("Pedri", "Gonzalez", 8, "ESP", 174, "CM", "R", 90, 0, 6, 0),
            ("Rodri", "Hernandez", 16, "ESP", 191, "CDM", "R", 91, 0, 6, 0),
            ("Jude", "Bellingham", 6, "ENG", 186, "CM", "R", 91, 2, 6, 0),
            ("Lamine", "Yamal", 10, "ESP", 180, "RW", "L", 91, 2, 0, 0),
            ("Kylian", "Mbappe", 9, "FRA", 178, "ST", "R", 92, 3, 6, 0),
            ("Vinicius", "Jr", 7, "BRA", 176, "LW", "R", 91, 4, 6, 0),
            # First 5 Subs: GK, CB, Wing, MID, ST (11..15)
            ("Gianluigi", "Donnarumma", 13, "ITA", 196, "GK", "R", 89, 0, 6, 0),
            ("Pau", "Cubarsi", 15, "ESP", 184, "CB", "R", 86, 0, 6, 0),
            ("Alphonso", "Davies", 19, "CAN", 183, "LB", "L", 86, 4, 6, 0),
            ("Florian", "Wirtz", 14, "GER", 177, "CAM", "R", 90, 0, 3, 1),
            ("Erling", "Haaland", 11, "NOR", 195, "ST", "L", 92, 0, 5, 1),
            # Reserves (16..20)
            ("Raphinha", "Belloli", 17, "BRA", 176, "ST", "L", 90, 1, 6, 0),
            ("Harry", "Kane", 18, "ENG", 188, "ST", "R", 91, 0, 6, 1),
            ("Bukayo", "Saka", 20, "ENG", 178, "RW", "L", 89, 4, 6, 0),
            ("Jamal", "Musiala", 21, "GER", 184, "CAM", "R", 90, 2, 6, 0),
            ("Vitinha", "Ferreira", 22, "POR", 172, "CDM", "R", 88, 0, 6, 0),
        ],
    },
}
