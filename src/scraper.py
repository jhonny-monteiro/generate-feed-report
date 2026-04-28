"""
Scraper para NFC-e (Nota Fiscal do Consumidor Eletrônica) do portal SPED.
Utiliza Playwright para renderizar a página com JavaScript.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from playwright.sync_api import sync_playwright, Page


@dataclass
class Produto:
    codigo: str
    descricao: str
    quantidade: float
    unidade: str
    valor_unitario: float
    valor_total: float
    ean: Optional[str] = None


@dataclass
class NotaFiscal:
    chave_acesso: str
    data_emissao: Optional[datetime]
    cnpj_emitente: str
    nome_emitente: str
    endereco_emitente: str
    numero_nf: str
    serie: str
    valor_total: float
    valor_pago: float
    qtde_itens: int
    produtos: list[Produto] = field(default_factory=list)


def _parse_float(valor: str) -> float:
    """
    Converte string de valor para float.
    Suporta formato brasileiro (1.234,56) e inglês/misto (754.68).
    """
    if not valor:
        return 0.0
    valor = valor.strip().replace("R$", "").replace(" ", "")
    if not valor:
        return 0.0

    if "," in valor:
        # Formato brasileiro: vírgula = decimal, ponto = milhar
        valor = valor.replace(".", "").replace(",", ".")
    elif valor.count(".") == 1:
        # Apenas um ponto: é separador decimal (formato inglês/misto)
        pass  # já no formato correto
    else:
        # Múltiplos pontos: são separadores de milhar
        valor = valor.replace(".", "")

    try:
        return float(valor)
    except ValueError:
        return 0.0


def _parse_data(texto: str) -> Optional[datetime]:
    """Extrai e converte data no formato dd/mm/yyyy HH:MM:SS ou dd/mm/yyyy."""
    if not texto:
        return None
    formatos = ["%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"]
    for fmt in formatos:
        try:
            return datetime.strptime(texto.strip(), fmt)
        except ValueError:
            continue
    # Tenta extrair via regex
    match = re.search(r"(\d{2}/\d{2}/\d{4})", texto)
    if match:
        try:
            return datetime.strptime(match.group(1), "%d/%m/%Y")
        except ValueError:
            pass
    return None


def _extrair_texto(page: Page, seletor: str) -> str:
    """Extrai texto de um elemento, retorna string vazia se não encontrar."""
    try:
        el = page.locator(seletor).first
        if el.count() > 0:
            return el.inner_text().strip()
    except Exception:
        pass
    return ""


def _encode_url(url: str) -> str:
    """Codifica caracteres especiais na URL preservando a estrutura base."""
    from urllib.parse import urlsplit, urlunsplit, quote
    parts = urlsplit(url)
    # Codifica apenas a query string, preservando = e & mas codificando |
    query = parts.query.replace("|", "%7C")
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def scrape_nfce(url: str, headless: bool = True) -> NotaFiscal:
    """
    Faz scraping de uma NFC-e a partir da URL do QR Code.

    Args:
        url: URL da NFC-e (ex: portalsped.fazenda.mg.gov.br/...)
        headless: Se True, executa o browser sem interface gráfica.

    Returns:
        NotaFiscal com todos os dados extraídos.
    """
    url = _encode_url(url)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            java_script_enabled=True,
        )
        # Remove o webdriver flag que identifica automação
        context.add_init_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )
        page = context.new_page()

        # Tenta com networkidle, cai para load em caso de timeout
        try:
            page.goto(url, wait_until="networkidle", timeout=30000)
        except Exception:
            page.goto(url, wait_until="load", timeout=30000)

        page.wait_for_timeout(2000)

        html = page.content()
        nf = _parsear_html(page, html, url)

        browser.close()
        return nf


def _parsear_html(page: Page, html: str, url: str) -> NotaFiscal:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "lxml")

    # ------------------------------------------------------------------ #
    # Chave de acesso (44 dígitos no parâmetro 'p' da URL)
    # ------------------------------------------------------------------ #
    chave = ""
    match = re.search(r"[?&]p=([0-9]{44})", url)
    if match:
        chave = match.group(1)

    # ------------------------------------------------------------------ #
    # Emitente — Tabela com colunas: Nome/Razão Social | CNPJ | IE | UF
    # ------------------------------------------------------------------ #
    nome_emitente = ""
    cnpj_emitente = ""
    endereco_emitente = ""

    for tabela in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True) for th in tabela.find_all("th")]
        if "CNPJ" in headers and any("Nome" in h or "Razão" in h for h in headers):
            linhas = tabela.find_all("tr")
            if len(linhas) >= 2:
                cols = [td.get_text(" ", strip=True) for td in linhas[1].find_all(["td", "th"])]
                if cols:
                    nome_emitente = cols[0] if cols else ""
                    cnpj_raw_td = cols[1] if len(cols) > 1 else ""
                    cnpj_emitente = cnpj_raw_td
            break

    # Fallback: CNPJ da chave de acesso
    if not cnpj_emitente and len(chave) == 44:
        cnpj_raw = chave[6:20]
        cnpj_emitente = (
            f"{cnpj_raw[:2]}.{cnpj_raw[2:5]}.{cnpj_raw[5:8]}"
            f"/{cnpj_raw[8:12]}-{cnpj_raw[12:14]}"
        )

    # Fallback: nome do emitente via cabeçalho da página
    if not nome_emitente:
        for tag in soup.find_all(["h4", "h3", "h2", "strong", "b"]):
            texto = tag.get_text(" ", strip=True)
            if len(texto) > 5 and not re.search(r"^\d", texto):
                nome_emitente = texto
                break

    # ------------------------------------------------------------------ #
    # Número e série da NF
    # ------------------------------------------------------------------ #
    numero_nf = ""
    serie = ""
    if len(chave) == 44:
        serie = str(int(chave[22:25]))
        numero_nf = str(int(chave[25:34]))

    texto_pagina = soup.get_text(" ")

    # ------------------------------------------------------------------ #
    # Data de emissão — Tabela 8: Modelo | Série | Número | Data Emissão
    # ------------------------------------------------------------------ #
    data_emissao = None
    # Procura linha com "Data Emissão" no cabeçalho
    for tabela in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True) for th in tabela.find_all("th")]
        if any("Emiss" in h for h in headers):
            linhas = tabela.find_all("tr")
            if len(linhas) >= 2:
                cols = [td.get_text(" ", strip=True) for td in linhas[1].find_all(["td", "th"])]
                # Última coluna é a data
                for col in reversed(cols):
                    data_emissao = _parse_data(col)
                    if data_emissao:
                        break
            if data_emissao:
                break

    # Fallback: extração via regex no texto completo
    if not data_emissao:
        data_match = re.search(
            r"Emiss[ãa]o[:\s]*(\d{2}/\d{2}/\d{4}[\s\d:]*)", texto_pagina, re.IGNORECASE
        )
        if data_match:
            data_emissao = _parse_data(data_match.group(1))
        elif len(chave) == 44:
            aamm = chave[2:6]
            try:
                data_emissao = datetime.strptime(aamm, "%y%m")
            except ValueError:
                pass

    # ------------------------------------------------------------------ #
    # Totais
    # ------------------------------------------------------------------ #
    valor_total = 0.0
    valor_pago = 0.0
    qtde_itens = 0

    total_match = re.search(
        r"Valor total\s*R\$\s*([\d.,]+)", texto_pagina, re.IGNORECASE
    )
    if total_match:
        valor_total = _parse_float(total_match.group(1))

    pago_match = re.search(
        r"Valor pago\s*R\$\s*([\d.,]+)", texto_pagina, re.IGNORECASE
    )
    if pago_match:
        valor_pago = _parse_float(pago_match.group(1))

    qtde_match = re.search(
        r"Qtde total de [íi]tens\s*(\d+)", texto_pagina, re.IGNORECASE
    )
    if qtde_match:
        qtde_itens = int(qtde_match.group(1))

    # ------------------------------------------------------------------ #
    # Produtos
    # ------------------------------------------------------------------ #
    produtos = _extrair_produtos(soup)

    return NotaFiscal(
        chave_acesso=chave,
        data_emissao=data_emissao,
        cnpj_emitente=cnpj_emitente,
        nome_emitente=nome_emitente,
        endereco_emitente=endereco_emitente,
        numero_nf=numero_nf,
        serie=serie,
        valor_total=valor_total,
        valor_pago=valor_pago,
        qtde_itens=qtde_itens,
        produtos=produtos,
    )


def _extrair_produtos(soup) -> list[Produto]:
    """
    Extrai os produtos da NFC-e.

    Layout observado no portal SPED/MG (table-striped):
      Col 0: "NOME PRODUTO (Código: XXXXX)"
      Col 1: "Qtde total de ítens: X,XXX"
      Col 2: "UN: kg"
      Col 3: "Valor total R$: R$ XX,XX"
    """
    produtos = []

    # --- Estratégia 1: tabela com classe table-striped (portal SPED/MG) ------
    tabela_striped = soup.find("table", class_="table-striped")
    if tabela_striped:
        for linha in tabela_striped.find_all("tr"):
            cols = [td.get_text(" ", strip=True) for td in linha.find_all(["td", "th"])]
            if len(cols) < 2:
                continue
            produto = _parsear_linha_sped(cols)
            if produto:
                produtos.append(produto)
        if produtos:
            return produtos

    # --- Estratégia 2: tabela com cabeçalho de itens -------------------------
    for tabela in soup.find_all("table"):
        cabecalho = tabela.get_text(" ", strip=True).lower()
        if any(k in cabecalho for k in ["descrição", "qtde", "quantidade", "valor unit"]):
            linhas = tabela.find_all("tr")
            for linha in linhas[1:]:
                cols = [td.get_text(" ", strip=True) for td in linha.find_all(["td", "th"])]
                if len(cols) >= 4:
                    produto = _montar_produto(cols)
                    if produto:
                        produtos.append(produto)
            if produtos:
                return produtos

    # --- Estratégia 3: blocos div -------------------------------------------
    for div in soup.find_all(
        "div", attrs={"class": re.compile(r"item|produto|linha", re.IGNORECASE)}
    ):
        produto = _parsear_item_texto(div.get_text(" ", strip=True))
        if produto:
            produtos.append(produto)

    return produtos


def _parsear_linha_sped(cols: list[str]) -> Optional[Produto]:
    """
    Parseia uma linha do layout do portal SPED (table-striped).

    Exemplo:
      cols[0] = "BATATA INGL (Código: 67249)"
      cols[1] = "Qtde total de ítens: 2.395"   <- quantidade em kg
      cols[2] = "UN: kg"
      cols[3] = "Valor total R$: R$ 16,72"
    """
    if len(cols) < 2:
        return None

    # Col 0: nome e código
    texto_nome = cols[0]
    codigo = ""
    codigo_match = re.search(r"\(C[oó]digo[:\s]*([\w\d]+)\)", texto_nome, re.IGNORECASE)
    if codigo_match:
        codigo = codigo_match.group(1)
        descricao = texto_nome[: codigo_match.start()].strip()
    else:
        descricao = texto_nome.strip()

    if not descricao:
        return None

    # Col 1: quantidade (label pode variar)
    quantidade = 0.0
    if len(cols) >= 2:
        qtde_match = re.search(r"([\d.,]+)\s*$", cols[1])
        if qtde_match:
            quantidade = _parse_float(qtde_match.group(1))

    # Col 2: unidade
    unidade = "UN"
    if len(cols) >= 3:
        un_match = re.search(r"UN[:\s]*([\w]+)", cols[2], re.IGNORECASE)
        if un_match:
            unidade = un_match.group(1).upper()

    # Col 3: valor total
    valor_total = 0.0
    if len(cols) >= 4:
        vt_match = re.search(r"R\$\s*([\d.,]+)", cols[3], re.IGNORECASE)
        if vt_match:
            valor_total = _parse_float(vt_match.group(1))

    if valor_total == 0.0:
        return None

    # Valor unitário calculado
    valor_unitario = (valor_total / quantidade) if quantidade > 0 else valor_total

    return Produto(
        codigo=codigo,
        descricao=descricao,
        quantidade=quantidade,
        unidade=unidade,
        valor_unitario=round(valor_unitario, 4),
        valor_total=valor_total,
    )


def _montar_produto(cols: list[str]) -> Optional[Produto]:
    """Monta um Produto a partir das colunas de uma linha de tabela."""
    # Layout mais comum: Código | Descrição | Qtde | Un | Vl.Unit | Vl.Total
    if len(cols) < 4:
        return None

    # Detecta qual coluna é qual pelo conteúdo
    codigo = ""
    descricao = ""
    quantidade = 0.0
    unidade = "UN"
    valor_unitario = 0.0
    valor_total = 0.0

    # Heurística simples baseada em posição
    if len(cols) >= 6:
        codigo = cols[0]
        descricao = cols[1]
        quantidade = _parse_float(cols[2])
        unidade = cols[3].upper() if cols[3] else "UN"
        valor_unitario = _parse_float(cols[4])
        valor_total = _parse_float(cols[5])
    elif len(cols) == 5:
        descricao = cols[0]
        quantidade = _parse_float(cols[1])
        unidade = cols[2].upper() if cols[2] else "UN"
        valor_unitario = _parse_float(cols[3])
        valor_total = _parse_float(cols[4])
    elif len(cols) == 4:
        descricao = cols[0]
        quantidade = _parse_float(cols[1])
        valor_unitario = _parse_float(cols[2])
        valor_total = _parse_float(cols[3])

    if not descricao or valor_total == 0.0:
        return None

    return Produto(
        codigo=codigo,
        descricao=descricao,
        quantidade=quantidade,
        unidade=unidade,
        valor_unitario=valor_unitario,
        valor_total=valor_total,
    )


def _parsear_item_texto(texto: str) -> Optional[Produto]:
    """Tenta extrair produto de um bloco de texto livre."""
    # Exemplo: "ARROZ BRANCO 5KG  Qtde: 2 UN  R$ 12,90  R$ 25,80"
    numeros = re.findall(r"[\d.,]+", texto)
    if len(numeros) < 2:
        return None

    descricao_match = re.match(r"^([A-Za-zÀ-ú\s\d%/.-]+?)(?:Qtde|R\$|\d)", texto)
    descricao = descricao_match.group(1).strip() if descricao_match else texto[:40]

    qtde_match = re.search(r"Qtde[:\s]*([\d.,]+)\s*(\w+)", texto, re.IGNORECASE)
    quantidade = _parse_float(qtde_match.group(1)) if qtde_match else 1.0
    unidade = qtde_match.group(2).upper() if qtde_match else "UN"

    valores = [_parse_float(n) for n in numeros if _parse_float(n) > 0]
    valor_total = valores[-1] if valores else 0.0
    valor_unitario = valores[-2] if len(valores) >= 2 else valor_total

    if not descricao or valor_total == 0.0:
        return None

    return Produto(
        codigo="",
        descricao=descricao,
        quantidade=quantidade,
        unidade=unidade,
        valor_unitario=valor_unitario,
        valor_total=valor_total,
    )
