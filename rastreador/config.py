"""Leitura e validação do produtos.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from rastreador.modelos import Produto
from rastreador.precos import para_numero

RAIZ = Path(__file__).resolve().parent.parent
ARQUIVO_PADRAO = RAIZ / "produtos.yaml"


@dataclass(frozen=True)
class Configuracao:
    produtos: list[Produto]
    intervalo_segundos: float = 5.0  # pausa entre requisições ao mesmo site
    queda_minima_pct: float = 5.0  # queda (%) que já merece alerta
    respeitar_robots: bool = True
    timeout_segundos: float = 20.0


class ErroDeConfiguracao(ValueError):
    pass


def carregar(caminho: Path | str = ARQUIVO_PADRAO) -> Configuracao:
    caminho = Path(caminho)
    if not caminho.exists():
        raise ErroDeConfiguracao(f"Arquivo não encontrado: {caminho}")

    dados = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    ajustes = dados.get("configuracao") or {}
    lista = dados.get("produtos") or []

    produtos: list[Produto] = []
    nomes: set[str] = set()
    for i, item in enumerate(lista, start=1):
        if not isinstance(item, dict):
            raise ErroDeConfiguracao(f"Produto #{i} precisa ser um bloco com nome e url.")
        nome = str(item.get("nome", "")).strip()
        url = str(item.get("url", "")).strip()
        if not nome or not url.startswith(("http://", "https://")):
            raise ErroDeConfiguracao(f"Produto #{i}: 'nome' e 'url' (http/https) são obrigatórios.")
        if nome in nomes:
            raise ErroDeConfiguracao(f"Nome repetido: '{nome}'. Cada produto precisa de um nome único.")
        nomes.add(nome)

        alvo = item.get("preco_alvo")
        preco_alvo = para_numero(alvo) if alvo is not None else None
        if alvo is not None and preco_alvo is None:
            raise ErroDeConfiguracao(f"'{nome}': preco_alvo inválido ({alvo!r}).")

        produtos.append(
            Produto(
                nome=nome,
                url=url,
                preco_alvo=preco_alvo,
                tipo=str(item.get("tipo", "auto")).strip().lower(),
            )
        )

    return Configuracao(
        produtos=produtos,
        intervalo_segundos=float(ajustes.get("intervalo_segundos", 5)),
        queda_minima_pct=float(ajustes.get("queda_minima_pct", 5)),
        respeitar_robots=bool(ajustes.get("respeitar_robots", True)),
        timeout_segundos=float(ajustes.get("timeout_segundos", 20)),
    )
