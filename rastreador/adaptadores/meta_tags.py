"""Plano B: lê o preço de meta tags (Open Graph) ou de atributos itemprop.

Exemplos que este adaptador entende:
    <meta property="product:price:amount" content="129.90">
    <meta property="og:price:amount" content="129.90">
    <span itemprop="price" content="129.90">
"""

from __future__ import annotations

from bs4 import BeautifulSoup

from rastreador.adaptadores.base import Adaptador
from rastreador.modelos import Produto, ResultadoExtracao
from rastreador.precos import para_numero

_PROPRIEDADES = ("product:price:amount", "og:price:amount", "product:sale_price:amount")


class AdaptadorMetaTags(Adaptador):
    nome = "meta-tags"

    def extrair(self, conteudo: str, produto: Produto) -> ResultadoExtracao | None:
        sopa = BeautifulSoup(conteudo, "html.parser")

        for propriedade in _PROPRIEDADES:
            tag = sopa.find("meta", attrs={"property": propriedade})
            if tag and (preco := para_numero(tag.get("content"))):
                return ResultadoExtracao(preco=preco)

        tag = sopa.find(attrs={"itemprop": "price"})
        if tag:
            preco = para_numero(tag.get("content") or tag.get_text())
            if preco:
                return ResultadoExtracao(preco=preco)

        return None
