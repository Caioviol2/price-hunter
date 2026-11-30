from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from rastreador.analise import avaliar, resumir, sinais_de_falso_desconto
from rastreador.modelos import Cotacao, Produto

FUSO = ZoneInfo("America/Sao_Paulo")
INICIO = datetime(2026, 11, 1, 8, 0, tzinfo=FUSO)
PRODUTO = Produto(nome="Fone", url="https://loja.com.br/fone", preco_alvo=200.0)


def leituras(*precos, disponivel=True):
    return [
        Cotacao("Fone", PRODUTO.url, p, None, disponivel, INICIO + timedelta(days=i), "json-ld")
        for i, p in enumerate(precos)
    ]


def nova(preco, dia, preco_original=None, disponivel=True):
    return Cotacao("Fone", PRODUTO.url, preco, preco_original, disponivel, INICIO + timedelta(days=dia), "json-ld")


def tipos(alertas):
    return [a.tipo for a in alertas]


def test_alerta_quando_cruza_o_alvo():
    assert "alvo" in tipos(avaliar(PRODUTO, nova(199, 3), leituras(250, 240, 230), 5))


def test_nao_repete_alerta_de_alvo():
    # já estava abaixo do alvo na leitura anterior: não avisa de novo
    assert "alvo" not in tipos(avaliar(PRODUTO, nova(195, 3), leituras(250, 240, 199), 5))


def test_minima_historica_precisa_de_historico_suficiente():
    assert "minima" not in tipos(avaliar(PRODUTO, nova(210, 2), leituras(250, 240), 5))
    assert "minima" in tipos(avaliar(PRODUTO, nova(210, 3), leituras(250, 240, 230), 5))


def test_queda_percentual():
    produto_sem_alvo = Produto(nome="Fone", url=PRODUTO.url)
    alertas = avaliar(produto_sem_alvo, nova(225, 4), leituras(250, 220, 250, 250), 5)
    assert tipos(alertas) == ["queda"]
    assert "10.0%" in alertas[0].mensagem


def test_queda_pequena_nao_alerta():
    produto_sem_alvo = Produto(nome="Fone", url=PRODUTO.url)
    assert avaliar(produto_sem_alvo, nova(245, 4), leituras(250, 220, 250, 250), 5) == []


def test_voltou_ao_estoque():
    anteriores = leituras(250, 250, 250)
    anteriores[-1] = nova(250, 2, disponivel=False)
    assert "voltou" in tipos(avaliar(PRODUTO, nova(250, 3), anteriores, 5))


def test_indisponivel_nao_gera_alerta_de_preco():
    assert avaliar(PRODUTO, nova(100, 3, disponivel=False), leituras(250, 240, 230), 5) == []


def test_falso_desconto_preco_ja_foi_menor():
    sinais = sinais_de_falso_desconto(nova(200, 4, preco_original=300), leituras(190, 200, 210, 220))
    assert any("já esteve em R$ 190,00" in s for s in sinais)


def test_falso_desconto_preco_de_inflado():
    sinais = sinais_de_falso_desconto(nova(200, 4, preco_original=400), leituras(220, 220, 220, 220))
    assert any("nunca" in s or "maior que qualquer" in s for s in sinais)


def test_falso_desconto_subiu_e_voltou():
    # 200 -> 260 (alta de 30%) e agora "cai" para 210
    sinais = sinais_de_falso_desconto(nova(210, 4), leituras(200, 200, 260, 260))
    assert any("subiu 30%" in s for s in sinais)


def test_desconto_real_nao_e_suspeito():
    assert sinais_de_falso_desconto(nova(180, 4, preco_original=220), leituras(220, 220, 220, 220)) == []


def test_resumo():
    historico = {"Fone": leituras(250, 230, 240, 199)}
    (r,) = resumir([PRODUTO], historico)
    assert r.atual.preco == 199
    assert (r.minimo, r.maximo) == (199, 250)
    assert r.no_alvo and r.na_minima
    assert round(r.variacao_pct, 1) == -17.1


def test_resumo_sem_leituras():
    (r,) = resumir([PRODUTO], {})
    assert r.atual is None and not r.no_alvo
