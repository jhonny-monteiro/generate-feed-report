"""
Integração com a API do Notion.
Envia os dados da NFC-e para um banco de dados existente no Notion.

Estrutura esperada do banco de dados (propriedades):
  - Nome        (title)      — nome do produto
  - Status      (select)     — sempre "Pago"
  - Categoria   (select)     — valor de NOTION_CATEGORIA (padrão: "Alimentação")
  - Data        (date)       — data de emissão da NF
  - Valor       (number/R$)  — valor total do item
  - Observacao  (rich_text)  — qtd + unidade + valor unitário
"""

import os
from dataclasses import replace
from notion_client import Client
from scraper import NotaFiscal, Produto
from produto_map import resolver


def _get_client() -> Client:
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        raise EnvironmentError(
            "NOTION_TOKEN não configurado. "
            "Defina-o no arquivo .env ou nos secrets do GitHub."
        )
    return Client(auth=token)


def _get_database_id() -> str:
    db_id = os.environ.get("NOTION_DATABASE_ID")
    if not db_id:
        raise EnvironmentError(
            "NOTION_DATABASE_ID não configurado. "
            "Defina-o no arquivo .env ou nos secrets do GitHub."
        )
    return db_id.replace("-", "").strip()


def _mesclar_duplicados(produtos: list[Produto]) -> list[Produto]:
    """Unifica produtos com mesma descrição, somando quantidades e valores totais."""
    agrupado: dict[str, Produto] = {}
    for p in produtos:
        if p.descricao in agrupado:
            ex = agrupado[p.descricao]
            agrupado[p.descricao] = replace(
                ex,
                quantidade=round(ex.quantidade + p.quantidade, 3),
                valor_total=round(ex.valor_total + p.valor_total, 2),
            )
        else:
            agrupado[p.descricao] = p
    return list(agrupado.values())


def _observacao(produto: Produto) -> str:
    """Monta o texto de observação com qtd, unidade e valor unitário."""
    return f"{produto.quantidade} {produto.unidade} × R$ {produto.valor_unitario:.2f}"


def _propriedades_produto(produto: Produto, nf: NotaFiscal) -> dict:
    """Monta o dicionário de propriedades para uma página do Notion."""
    nome_fmt, categoria_map = resolver(produto.descricao)
    categoria = categoria_map or os.environ.get("NOTION_CATEGORIA", "Alimentação")

    props: dict = {
        "Nome": {
            "title": [{"text": {"content": nome_fmt[:2000]}}]
        },
        "Status": {
            "status": {"name": "Pago"}
        },
        "Valor": {
            "number": produto.valor_total
        },
        "Descrição": {
            "rich_text": [{"text": {"content": _observacao(produto)}}]
        },
    }

    if categoria:
        props["Categoria"] = {"select": {"name": categoria}}

    if nf.data_emissao:
        props["Data"] = {
            "date": {"start": nf.data_emissao.strftime("%Y-%m-%d")}
        }

    return props


def enviar_nota_fiscal(nf: NotaFiscal) -> list[str]:
    """Envia todos os produtos de uma NF para o banco de dados do Notion."""
    client = _get_client()
    database_id = _get_database_id()

    produtos = _mesclar_duplicados(nf.produtos)
    total_original = len(nf.produtos)
    total = len(produtos)
    merged = total_original - total
    msg = f"Enviando {total} produto(s) para o Notion"
    if merged > 0:
        msg += f" ({merged} duplicado(s) unificado(s))"
    print(msg + "...")

    paginas_criadas = []
    for i, produto in enumerate(produtos, start=1):
        props = _propriedades_produto(produto, nf)
        try:
            response = client.pages.create(
                parent={"database_id": database_id},
                properties=props,
            )
            paginas_criadas.append(response.get("url", ""))
            print(f"  [{i}/{total}] ✓ {produto.descricao}")
        except Exception as e:
            print(f"  [{i}/{total}] ✗ Erro ao enviar '{produto.descricao}': {e}")

    return paginas_criadas
