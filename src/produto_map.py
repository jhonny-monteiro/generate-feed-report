"""Mapeamento de produtos: código abreviado da NFC-e → (nome amigável, categoria).

Edite este arquivo para adicionar ou ajustar nomes e categorias.
O código varre a lista de cima para baixo e usa o primeiro prefixo que bater.

Formato de cada entrada:
    ("PREFIXO_DO_CODIGO", "Nome Amigável", "Categoria")
    ("PREFIXO_DO_CODIGO", "Nome Amigável", None)  ← usa NOTION_CATEGORIA do .env
"""

from __future__ import annotations

# (prefixo_do_código, nome_amigável, categoria | None)
_MAPA: list[tuple[str, str, str | None]] = [
    # ── Carnes e frios ────────────────────────────────────────────────────────
    ("BATATA INGL",          "Batata Inglesa",                     "Obrigação"),
    ("PATINHO BOVINO",       "Patinho Bovino",                     "Obrigação"),
    ("LINGUICA PERDIGAO",    "Linguiça Perdigão",                  "Obrigação"),
    ("LING PERD CAL",        "Linguiça Perdigão Calabresa",        "Obrigação"),
    ("BACON SEARA",          "Bacon Seara",                        "Obrigação"),
    ("PET TILAP",            "Peixe Tilápia",                      "Obrigação"),
    ("PRESUNTO SADIA",       "Presunto Sadia",                     "Obrigação"),
    ("FILEZ FGO",            "Filé de Frango",                     "Obrigação"),
    # ── Laticínios ────────────────────────────────────────────────────────────
    ("QJO MUSS",             "Queijo Mussarela",                   "Obrigação"),
    ("LTE L V ITAM",         "Leite Italac",                       "Obrigação"),
    ("CR LTE NEST",          "Creme de Leite Nestlé",              "Obrigação"),
    # ── Hortifruti ────────────────────────────────────────────────────────────
    ("ALFACE HIDROPONICA",   "Alface Hidropônica",                 "Obrigação"),
    ("PERA",                 "Pera",                               "Obrigação"),
    # ── Padaria ───────────────────────────────────────────────────────────────
    ("PAO FOR TR",           "Pão de Forma",                       "Obrigação"),
    ("PAO MEL BAUD",         "Pão de Mel Bauducco",                "Lazer"),
    ("PAO FRANC",            "Pão Francês",                        "Obrigação"),
    # ── Biscoitos e doces ─────────────────────────────────────────────────────
    ("BISC RANCHEIRO",       "Biscoito Rancheiro",                 "Lazer"),
    ("BISC NEST PAS",        "Biscoito Passatempo Nestlé",         "Lazer"),
    ("BISC VIL MAIZ",        "Biscoito Vilma Maizena",             "Lazer"),
    ("BISC BAUD COOK",       "Biscoito Bauducco Cookies",          "Lazer"),
    ("BISC BAUD C BISC",     "Biscoito Bauducco",                  "Lazer"),
    ("BISC BAUD CEREA",      "Biscoito Bauducco Cereais",          "Lazer"),
    ("BISC DANIX RECH",      "Biscoito Danix Recheado",            "Lazer"),
    ("BISC COOKIES",         "Biscoito Cookies",                   "Lazer"),
    ("WAFER LOOK",           "Wafer Look",                         "Lazer"),
    # ── Massas, grãos e cereais ───────────────────────────────────────────────
    ("MAC VILM SE PEN",      "Macarrão Vilma Penne",               "Obrigação"),
    ("MAC GALO SE PAR",      "Macarrão Galo Parafuso",             "Obrigação"),
    ("MAC GALO SE ESP",      "Macarrão Galo Espaguete",            "Obrigação"),
    ("ARR VASCONC",          "Arroz Vasconcelos",                  "Obrigação"),
    # ── Enlatados e condimentos ───────────────────────────────────────────────
    ("MILH VDE M MAIS",      "Milho Verde Mais",                   "Obrigação"),
    ("MOL TOM HEINZ",        "Molho de Tomate Heinz",              "Obrigação"),
    ("KETCH HEINZ",          "Ketchup Heinz",                      "Obrigação"),
    # ── Bebidas ───────────────────────────────────────────────────────────────
    ("ACHOC NESCAU",         "Achocolatado Nescau",                "Obrigação"),
    ("CAFE CAP 3 COR",       "Cappuccino 3 Corações",              "Lazer"),
    ("BEB MISTA D VAL",      "Suco Del Valle",                     "Obrigação"),
    ("REFR ANT ZERO",        "Refrigerante Antarctica Zero",       "Lazer"),
    ("BEB EN MONST",         "Energético Monster",                 "Lazer"),
    ("REF PO FRESH",         "Refresco Fresh",                     "Lazer"),
    # ── Bolos e sobremesas ────────────────────────────────────────────────────
    ("M BOLO FLEIS CH",      "Mistura Bolo Fleischmann Chocolate", "Lazer"),
    ("M BOLO FLEIS L",       "Mistura Bolo Fleischmann Laranja",   "Lazer"),
    ("MIST BOLO FLEIS",      "Mistura Bolo Fleischmann",           "Lazer"),
    # ── Limpeza e higiene ─────────────────────────────────────────────────────
    ("DET LIQ YPE",          "Detergente Ypê",                     "Obrigação"),
    ("TOALHA PAP SCALA",     "Toalha de Papel Scala",              "Obrigação"),
    ("SAB FLOR YPE",         "Sabonete Flor Ypê",                  "Obrigação"),
    ("AP BARBA PREST",       "Aparelho de Barbear Prestobarba",    "Obrigação"),
    ("P HIG PERS FD",        "Papel Higiênico Personal",           "Obrigação"),
    ("ABS H INTIMUS",        "Absorvente Intimus",                 "Obrigação"),
    ("LIXEIRA BLESSED",      "Lixeira",                            "Obrigação"),
]


def resolver(descricao: str) -> tuple[str, str | None]:
    """Recebe a descrição abreviada da NFC-e e retorna (nome_formatado, categoria).

    - nome_formatado: "Nome Amigável (CODIGO_ORIGINAL)" se houver mapeamento,
      ou apenas "CODIGO_ORIGINAL" se não encontrar.
    - categoria: valor do mapa, ou None (usa NOTION_CATEGORIA do .env).
    """
    upper = descricao.strip().upper()
    for prefixo, nome, categoria in _MAPA:
        if upper.startswith(prefixo.upper()):
            return f"{nome} ({descricao})", categoria
    return descricao, None
