"""Contrato que todo adaptador de loja segue."""

from __future__ import annotations

from abc import ABC, abstractmethod

from rastreador.modelos import Produto, ResultadoExtracao


class Adaptador(ABC):
    """Sabe extrair o preço de um tipo de página/loja.

    Para criar um adaptador novo, herde desta classe, dê um `nome` e
    implemente `extrair`. Depois registre-o em adaptadores/__init__.py.
    """

    nome: str = "base"

    @abstractmethod
    def extrair(self, conteudo: str, produto: Produto) -> ResultadoExtracao | None:
        """Recebe o conteúdo baixado e devolve o preço, ou None se não achar."""

    def url_de_coleta(self, produto: Produto) -> str:
        """Qual endereço baixar. Por padrão, a própria página do produto."""
        return produto.url
