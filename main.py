"""
Ponto de entrada principal.

Uso:
    python main.py <url>              # URL da NFC-e diretamente
    python main.py <arquivo.txt>      # arquivo com uma URL por linha
"""

import sys
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent / "src"))

from scraper import scrape_nfce
from notion_pusher import enviar_nota_fiscal


def _ler_urls(entrada: str) -> list[str]:
    if entrada.startswith("http"):
        return [entrada.strip()]

    caminho = Path(entrada)
    if not caminho.exists():
        print(f"Arquivo não encontrado: {caminho}")
        sys.exit(1)

    urls = [
        linha.strip()
        for linha in caminho.read_text(encoding="utf-8").splitlines()
        if linha.strip().startswith("http")
    ]
    if not urls:
        print(f"Nenhuma URL encontrada em: {caminho}")
        sys.exit(1)
    return urls


def processar_url(url: str) -> None:
    print(f"\n{'='*60}")
    print(f"Processando: {url[:80]}...")
    print(f"{'='*60}")

    headless = os.environ.get("HEADLESS", "true").lower() != "false"
    nf = scrape_nfce(url, headless=headless)

    print(f"NF #{nf.numero_nf} | {nf.nome_emitente}")
    print(f"Data : {nf.data_emissao.strftime('%d/%m/%Y %H:%M') if nf.data_emissao else 'N/A'}")
    print(f"Total: R$ {nf.valor_total:.2f}  ({len(nf.produtos)} produtos extraídos)\n")

    if not nf.produtos:
        print("Nenhum produto encontrado. Tente com HEADLESS=false para depurar.")
        return

    for p in nf.produtos:
        print(
            f"  {p.descricao:<40} "
            f"{p.quantidade:>6} {p.unidade:<3}  "
            f"R$ {p.valor_unitario:>7.2f}  =>  R$ {p.valor_total:>7.2f}"
        )

    urls_criadas = enviar_nota_fiscal(nf)
    print(f"\n✓ {len(urls_criadas)} registro(s) criado(s) no Notion.")


def main() -> None:
    if len(sys.argv) < 2:
        print("Uso: python main.py <url|arquivo.txt>")
        sys.exit(1)

    urls = _ler_urls(sys.argv[1])
    print(f"URLs a processar: {len(urls)}")

    for url in urls:
        try:
            processar_url(url)
        except Exception as e:
            print(f"\nErro ao processar {url[:60]}: {e}")
            raise


if __name__ == "__main__":
    main()
