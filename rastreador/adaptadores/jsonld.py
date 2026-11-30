"""Lê o preço do JSON-LD (schema.org/Product) que a maioria das lojas publica.

Lojas colocam esse bloco na página para o Google mostrar preço nos resultados
de busca, então ele costuma ser a fonte mais confiável e estável:

    <script type="application/ld+json">
      {"@type": "Product", "offers": {"price": "129.90", ...}}
    </script>
"""

from __future__ import annotations

import json
from collections.abc import Iterator

from bs4 import BeautifulSoup

from rastreador.adaptadores.base import Adaptador
from rastreador.modelos import Produto, ResultadoExtracao
from rastreador.precos import para_numero


def _tem_tipo(item: dict, tipo: str) -> bool:
    valor = item.get("@type")
    if isinstance(valor, list):
        return tipo in valor
    return valor == tipo


def _percorrer(dado: object) -> Iterator[dict]:
    """Visita todos os dicionários do JSON, em qualquer profundidade."""
    if isinstance(dado, dict):
        yield dado
        for valor in dado.values():
            yield from _percorrer(valor)
    elif isinstance(dado, list):
        for item in dado:
            yield from _percorrer(item)


def _ofertas(produto_ld: dict) -> list[dict]:
    ofertas = produto_ld.get("offers")
    if isinstance(ofertas, dict):
        # AggregateOffer pode trazer as ofertas individuais dentro de "offers"
        internas = ofertas.get("offers")
        if isinstance(internas, list) and internas:
            return [o for o in internas if isinstance(o, dict)]
        return [ofertas]
    if isinstance(ofertas, list):
        return [o for o in ofertas if isinstance(o, dict)]
    return []


def _preco_da_oferta(oferta: dict) -> float | None:
    for campo in ("price", "lowPrice"):
        preco = para_numero(oferta.get(campo))
        if preco:
            return preco
    especificacao = oferta.get("priceSpecification")
    if isinstance(especificacao, dict):
        return para_numero(especificacao.get("price"))
    if isinstance(especificacao, list):
        for item in especificacao:
            if isinstance(item, dict) and (preco := para_numero(item.get("price"))):
                return preco
    return None


def _disponivel(oferta: dict) -> bool:
    disponibilidade = str(oferta.get("availability", "InStock"))
    return not any(s in disponibilidade for s in ("OutOfStock", "SoldOut", "Discontinued"))


class AdaptadorJsonLd(Adaptador):
    nome = "json-ld"

    def extrair(self, conteudo: str, produto: Produto) -> ResultadoExtracao | None:
        sopa = BeautifulSoup(conteudo, "html.parser")
        candidatos: list[tuple[float, bool]] = []

        for script in sopa.find_all("script", type="application/ld+json"):
            try:
                dado = json.loads(script.string or "")
            except (json.JSONDecodeError, TypeError):
                continue  # alguns sites publicam JSON quebrado; só ignoramos
            for item in _percorrer(dado):
                if not _tem_tipo(item, "Product"):
                    continue
                for oferta in _ofertas(item):
                    preco = _preco_da_oferta(oferta)
                    if preco:
                        candidatos.append((preco, _disponivel(oferta)))

        if not candidatos:
            return None

        # Prefere ofertas disponíveis; entre elas, o menor preço.
        disponiveis = [c for c in candidatos if c[1]]
        preco, disponivel = min(disponiveis or candidatos)
        return ResultadoExtracao(preco=preco, disponivel=disponivel)
