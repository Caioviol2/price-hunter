from pathlib import Path

import pytest

from rastreador.adaptadores import adaptadores_para
from rastreador.adaptadores.jsonld import AdaptadorJsonLd
from rastreador.adaptadores.meta_tags import AdaptadorMetaTags
from rastreador.adaptadores.vtex import AdaptadorVtex
from rastreador.modelos import Produto

FIXTURES = Path(__file__).parent / "fixtures"


def ler(nome: str) -> str:
    return (FIXTURES / nome).read_text(encoding="utf-8")


PRODUTO = Produto(nome="Teste", url="https://www.loja.com.br/produto")


def test_jsonld_pega_menor_preco_disponivel_e_ignora_json_quebrado():
    resultado = AdaptadorJsonLd().extrair(ler("pagina_jsonld.html"), PRODUTO)
    # 199,90 está esgotado, então o menor disponível é 229,90
    assert resultado.preco == 229.9
    assert resultado.disponivel is True


def test_jsonld_produto_esgotado():
    html = """<script type="application/ld+json">
      {"@type": "Product", "offers": {"price": 50, "availability": "https://schema.org/OutOfStock"}}
    </script>"""
    resultado = AdaptadorJsonLd().extrair(html, PRODUTO)
    assert resultado.preco == 50.0
    assert resultado.disponivel is False


def test_jsonld_aggregate_offer():
    html = """<script type="application/ld+json">
      {"@type": ["Product"], "offers": {"@type": "AggregateOffer", "lowPrice": "79.90", "highPrice": "99.90"}}
    </script>"""
    assert AdaptadorJsonLd().extrair(html, PRODUTO).preco == 79.9


def test_jsonld_sem_produto_retorna_none():
    assert AdaptadorJsonLd().extrair("<html><body>nada</body></html>", PRODUTO) is None


def test_meta_tags():
    resultado = AdaptadorMetaTags().extrair(ler("pagina_meta.html"), PRODUTO)
    assert resultado.preco == 1299.0


def test_meta_itemprop():
    html = '<div><span itemprop="price" content="59.90">R$ 59,90</span></div>'
    assert AdaptadorMetaTags().extrair(html, PRODUTO).preco == 59.9


def test_vtex_monta_url_da_api():
    produto = Produto(nome="Tênis", url="https://www.loja.com.br/tenis-corrida-azul/p", tipo="vtex")
    assert AdaptadorVtex().url_de_coleta(produto) == (
        "https://www.loja.com.br/api/catalog_system/pub/products/search/tenis-corrida-azul/p"
    )


def test_vtex_rejeita_url_que_nao_e_produto():
    produto = Produto(nome="X", url="https://www.loja.com.br/categoria", tipo="vtex")
    with pytest.raises(ValueError):
        AdaptadorVtex().url_de_coleta(produto)


def test_vtex_menor_preco_entre_skus_disponiveis():
    resultado = AdaptadorVtex().extrair(ler("vtex_busca.json"), PRODUTO)
    # o tamanho 38 (289,90) está sem estoque
    assert resultado.preco == 319.9
    assert resultado.preco_original == 399.9
    assert resultado.disponivel is True


def test_vtex_resposta_vazia():
    assert AdaptadorVtex().extrair("[]", PRODUTO) is None


def test_registro_por_tipo():
    assert [a.nome for a in adaptadores_para(PRODUTO)] == ["json-ld", "meta-tags"]
    vtex = Produto(nome="V", url="https://a.com/x/p", tipo="vtex")
    assert [a.nome for a in adaptadores_para(vtex)] == ["vtex"]
    with pytest.raises(ValueError):
        adaptadores_para(Produto(nome="Z", url="https://a.com", tipo="outro"))


def test_loja_sem_www():
    assert PRODUTO.loja == "loja.com.br"
