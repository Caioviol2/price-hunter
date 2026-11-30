"""Registro de adaptadores: decide quais tentar para cada produto."""

from __future__ import annotations

from rastreador.adaptadores.base import Adaptador
from rastreador.adaptadores.jsonld import AdaptadorJsonLd
from rastreador.adaptadores.meta_tags import AdaptadorMetaTags
from rastreador.adaptadores.vtex import AdaptadorVtex
from rastreador.modelos import Produto

# Ordem importa: o primeiro que encontrar um preço vence.
_POR_TIPO: dict[str, list[type[Adaptador]]] = {
    "auto": [AdaptadorJsonLd, AdaptadorMetaTags],
    "vtex": [AdaptadorVtex],
}


def adaptadores_para(produto: Produto) -> list[Adaptador]:
    try:
        classes = _POR_TIPO[produto.tipo]
    except KeyError:
        tipos = ", ".join(_POR_TIPO)
        raise ValueError(f"Tipo '{produto.tipo}' desconhecido em '{produto.nome}'. Use: {tipos}") from None
    return [classe() for classe in classes]


__all__ = ["Adaptador", "adaptadores_para"]
