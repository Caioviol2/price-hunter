"""Histórico de preços em CSV (data/historico.csv).

Por que CSV e não um banco? Porque o GitHub Actions faz commit do arquivo a
cada coleta: um CSV mostra no GitHub exatamente qual preço mudou em cada
commit, e o próprio GitHub exibe o arquivo como tabela.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from rastreador.config import RAIZ
from rastreador.modelos import Cotacao

ARQUIVO_HISTORICO = RAIZ / "data" / "historico.csv"
ARQUIVO_EXECUCAO = RAIZ / "data" / "ultima_execucao.json"
COLUNAS = ["coletado_em", "produto", "url", "preco", "preco_original", "disponivel", "fonte"]


def carregar(caminho: Path = ARQUIVO_HISTORICO) -> list[Cotacao]:
    if not caminho.exists():
        return []
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return [
            Cotacao(
                produto=linha["produto"],
                url=linha["url"],
                preco=float(linha["preco"]),
                preco_original=float(linha["preco_original"]) if linha["preco_original"] else None,
                disponivel=linha["disponivel"] == "1",
                coletado_em=datetime.fromisoformat(linha["coletado_em"]),
                fonte=linha.get("fonte", ""),
            )
            for linha in csv.DictReader(arquivo)
        ]


def adicionar(cotacoes: list[Cotacao], caminho: Path = ARQUIVO_HISTORICO) -> None:
    if not cotacoes:
        return
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = not caminho.exists()
    with caminho.open("a", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS)
        if novo:
            escritor.writeheader()
        for c in cotacoes:
            escritor.writerow(
                {
                    "coletado_em": c.coletado_em.isoformat(),
                    "produto": c.produto,
                    "url": c.url,
                    "preco": f"{c.preco:.2f}",
                    "preco_original": f"{c.preco_original:.2f}" if c.preco_original else "",
                    "disponivel": "1" if c.disponivel else "0",
                    "fonte": c.fonte,
                }
            )


def por_produto(cotacoes: list[Cotacao]) -> dict[str, list[Cotacao]]:
    """Agrupa as cotações por produto, em ordem cronológica."""
    grupos: dict[str, list[Cotacao]] = defaultdict(list)
    for c in sorted(cotacoes, key=lambda c: c.coletado_em):
        grupos[c.produto].append(c)
    return dict(grupos)


def salvar_execucao(dados: dict, caminho: Path = ARQUIVO_EXECUCAO) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def carregar_execucao(caminho: Path = ARQUIVO_EXECUCAO) -> dict:
    if not caminho.exists():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))
