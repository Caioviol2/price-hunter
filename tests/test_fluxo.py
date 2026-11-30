"""Testes de ponta a ponta sem internet: configuração, coleta simulada, histórico e relatório."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from rastreador import alertas, analise, config, historico, relatorio
from rastreador.coletor import Coletor
from rastreador.modelos import Alerta, Cotacao

FIXTURES = Path(__file__).parent / "fixtures"


class RespostaFalsa:
    def __init__(self, texto, status=200):
        self.text, self.status_code = texto, status
        self.ok = status < 400

    def raise_for_status(self):
        if not self.ok:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class SessaoFalsa:
    """Imita requests.Session devolvendo arquivos locais em vez de acessar a internet."""

    def __init__(self, rotas):
        self.rotas, self.headers, self.chamadas = rotas, {}, []

    def get(self, url, timeout=None):
        self.chamadas.append(url)
        for trecho, resposta in self.rotas.items():
            if trecho in url:
                return resposta
        return RespostaFalsa("", 404)


@pytest.fixture
def yaml_produtos(tmp_path):
    arquivo = tmp_path / "produtos.yaml"
    arquivo.write_text(
        """
configuracao:
  intervalo_segundos: 0
produtos:
  - nome: Fone
    url: https://loja-a.com.br/fone
    preco_alvo: "R$ 240,00"
  - nome: Tênis
    url: https://loja-b.com.br/tenis-azul/p
    tipo: vtex
  - nome: Bloqueado
    url: https://loja-c.com.br/privado/item
""",
        encoding="utf-8",
    )
    return arquivo


def test_config_valida(yaml_produtos):
    cfg = config.carregar(yaml_produtos)
    assert [p.nome for p in cfg.produtos] == ["Fone", "Tênis", "Bloqueado"]
    assert cfg.produtos[0].preco_alvo == 240.0
    assert cfg.produtos[1].tipo == "vtex"


def test_config_nome_repetido(tmp_path):
    arquivo = tmp_path / "p.yaml"
    arquivo.write_text("produtos:\n  - {nome: A, url: 'https://a.com'}\n  - {nome: A, url: 'https://b.com'}\n")
    with pytest.raises(config.ErroDeConfiguracao):
        config.carregar(arquivo)


def test_coleta_completa_com_robots_e_falhas(yaml_produtos):
    sessao = SessaoFalsa(
        {
            "loja-c.com.br/robots.txt": RespostaFalsa("User-agent: *\nDisallow: /privado/"),
            "robots.txt": RespostaFalsa("", 404),
            "loja-a.com.br/fone": RespostaFalsa((FIXTURES / "pagina_jsonld.html").read_text(encoding="utf-8")),
            "/api/catalog_system/pub/products/search/tenis-azul/p": RespostaFalsa(
                (FIXTURES / "vtex_busca.json").read_text(encoding="utf-8")
            ),
        }
    )
    cotacoes, falhas = Coletor(config.carregar(yaml_produtos), sessao).coletar_todos()

    assert {c.produto: c.preco for c in cotacoes} == {"Fone": 229.9, "Tênis": 319.9}
    assert [f.produto for f in falhas] == ["Bloqueado"]
    assert "robots" in falhas[0].motivo
    # a página bloqueada nunca foi baixada
    assert not any("/privado/" in url for url in sessao.chamadas)


def test_historico_ida_e_volta(tmp_path):
    arquivo = tmp_path / "historico.csv"
    momento = datetime(2026, 11, 30, 8, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
    historico.adicionar([Cotacao("Fone", "https://a.com", 229.9, 299.9, True, momento, "json-ld")], arquivo)
    historico.adicionar([Cotacao("Fone", "https://a.com", 219.9, None, False, momento, "json-ld")], arquivo)

    lidas = historico.carregar(arquivo)
    assert [c.preco for c in lidas] == [229.9, 219.9]
    assert lidas[0].preco_original == 299.9 and lidas[1].preco_original is None
    assert lidas[1].disponivel is False
    assert lidas[0].coletado_em == momento


def test_relatorio_gera_html(tmp_path, yaml_produtos):
    cfg = config.carregar(yaml_produtos)
    momento = datetime(2026, 11, 30, 8, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
    dados = {"Fone": [Cotacao("Fone", "https://loja-a.com.br/fone", 229.9, None, True, momento, "json-ld")]}
    destino = relatorio.gerar(
        analise.resumir(cfg.produtos, dados),
        {"executado_em": momento.isoformat(), "falhas": [{"produto": "Bloqueado", "motivo": "robots"}]},
        tmp_path,
    )
    pagina = destino.read_text(encoding="utf-8")
    assert "R$ 229,90" in pagina
    assert "No preço-alvo" in pagina
    assert "Ainda sem leituras" in pagina  # Tênis ainda não tem histórico
    assert "Falhas na última coleta" in pagina
    assert "$" not in pagina.replace("R$", "")  # nenhum marcador do modelo sobrou


def test_mensagem_telegram_escapa_html():
    texto = alertas.montar_mensagem(
        [Alerta("Fone <Pro>", "alvo", "Chegou ao alvo", "https://a.com/?x=1&y=2")]
    )
    assert "Fone &lt;Pro&gt;" in texto
    assert "&amp;y=2" in texto
    assert "🎯" in texto
