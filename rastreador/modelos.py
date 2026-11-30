"""Estruturas de dados usadas em todo o projeto."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse


@dataclass(frozen=True)
class Produto:
    """Um produto que queremos acompanhar, lido do produtos.yaml."""

    nome: str
    url: str
    preco_alvo: float | None = None
    tipo: str = "auto"  # "auto" (lê o HTML da página) ou "vtex" (usa a API da loja)

    @property
    def loja(self) -> str:
        """Domínio da loja, sem o 'www.' (ex.: kabum.com.br)."""
        dominio = urlparse(self.url).netloc.lower()
        return dominio.removeprefix("www.")


@dataclass(frozen=True)
class ResultadoExtracao:
    """O que um adaptador conseguiu tirar de uma página."""

    preco: float
    preco_original: float | None = None  # preço "de", quando a loja mostra um desconto
    disponivel: bool = True


@dataclass(frozen=True)
class Cotacao:
    """Uma leitura de preço de um produto em um momento."""

    produto: str
    url: str
    preco: float
    preco_original: float | None
    disponivel: bool
    coletado_em: datetime
    fonte: str  # qual adaptador encontrou o preço


@dataclass(frozen=True)
class Alerta:
    """Algo que merece aviso (preço caiu, bateu o alvo etc.)."""

    produto: str
    tipo: str
    mensagem: str
    url: str
