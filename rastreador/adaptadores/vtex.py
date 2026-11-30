"""Lojas feitas em VTEX: usa a API pública de catálogo em vez do HTML.

Toda loja VTEX expõe a busca de catálogo. Para um produto em
    https://loja.com.br/nome-do-produto/p
a API correspondente é
    https://loja.com.br/api/catalog_system/pub/products/search/nome-do-produto/p

A resposta traz cada SKU (tamanho/cor) e, para cada vendedor, o
`commertialOffer` com Price (preço atual), ListPrice (preço "de") e
AvailableQuantity. Usamos o menor preço entre os SKUs disponíveis.
"""

from __future__ import annotations

import json
from urllib.parse import urlparse

from rastreador.adaptadores.base import Adaptador
from rastreador.modelos import Produto, ResultadoExtracao
from rastreador.precos import para_numero


class AdaptadorVtex(Adaptador):
    nome = "vtex"

    def url_de_coleta(self, produto: Produto) -> str:
        partes = urlparse(produto.url)
        caminho = partes.path.rstrip("/")
        if not caminho.endswith("/p"):
            raise ValueError(
                f"URL VTEX deve terminar em /p (página de produto): {produto.url}"
            )
        return f"{partes.scheme}://{partes.netloc}/api/catalog_system/pub/products/search{caminho}"

    def extrair(self, conteudo: str, produto: Produto) -> ResultadoExtracao | None:
        try:
            resultado = json.loads(conteudo)
        except json.JSONDecodeError:
            return None
        if not isinstance(resultado, list) or not resultado:
            return None

        ofertas = []  # (preço, preço_de, disponível)
        for item in resultado[0].get("items", []):
            for vendedor in item.get("sellers", []):
                oferta = vendedor.get("commertialOffer") or {}
                preco = para_numero(oferta.get("Price"))
                if not preco:
                    continue
                preco_de = para_numero(oferta.get("ListPrice"))
                disponivel = (oferta.get("AvailableQuantity") or 0) > 0
                ofertas.append((preco, preco_de, disponivel))

        if not ofertas:
            return None

        disponiveis = [o for o in ofertas if o[2]]
        preco, preco_de, disponivel = min(disponiveis or ofertas, key=lambda o: o[0])
        return ResultadoExtracao(
            preco=preco,
            preco_original=preco_de if preco_de and preco_de > preco else None,
            disponivel=disponivel,
        )
