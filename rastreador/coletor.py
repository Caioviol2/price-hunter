"""Baixa as páginas e passa o conteúdo pelos adaptadores.

Boas práticas de coleta aplicadas aqui:
- respeita o robots.txt de cada site (pode ser desligado no produtos.yaml);
- espera um intervalo entre requisições ao mesmo domínio;
- tenta de novo, com espera crescente, quando o site falha temporariamente;
- uma falha em um produto não derruba a coleta dos outros.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from urllib import robotparser
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests

from rastreador.adaptadores import adaptadores_para
from rastreador.config import Configuracao
from rastreador.modelos import Cotacao, Produto

FUSO = ZoneInfo("America/Sao_Paulo")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 price-hunter"
)
TENTATIVAS = 3

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Falha:
    produto: str
    motivo: str


class Coletor:
    def __init__(self, config: Configuracao, sessao: requests.Session | None = None):
        self.config = config
        self.sessao = sessao or requests.Session()
        self.sessao.headers.update(
            {"User-Agent": USER_AGENT, "Accept-Language": "pt-BR,pt;q=0.9"}
        )
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}
        self._ultima_visita: dict[str, float] = {}

    # ---------- regras de boa vizinhança ----------

    def _permitido(self, url: str) -> bool:
        if not self.config.respeitar_robots:
            return True
        partes = urlparse(url)
        base = f"{partes.scheme}://{partes.netloc}"
        if base not in self._robots:
            leitor = robotparser.RobotFileParser()
            try:
                resposta = self.sessao.get(f"{base}/robots.txt", timeout=self.config.timeout_segundos)
                leitor.parse(resposta.text.splitlines() if resposta.ok else [])
            except requests.RequestException:
                leitor = None  # sem robots.txt acessível: seguimos
            self._robots[base] = leitor
        leitor = self._robots[base]
        return leitor is None or leitor.can_fetch(USER_AGENT, url)

    def _esperar_vez(self, url: str) -> None:
        dominio = urlparse(url).netloc
        ultima = self._ultima_visita.get(dominio)
        if ultima is not None:
            falta = self.config.intervalo_segundos - (time.monotonic() - ultima)
            if falta > 0:
                time.sleep(falta)
        self._ultima_visita[dominio] = time.monotonic()

    def _baixar(self, url: str) -> str:
        ultimo_erro: Exception | None = None
        for tentativa in range(1, TENTATIVAS + 1):
            self._esperar_vez(url)
            try:
                resposta = self.sessao.get(url, timeout=self.config.timeout_segundos)
                if resposta.status_code in (429, 500, 502, 503, 504):
                    raise requests.HTTPError(f"HTTP {resposta.status_code}", response=resposta)
                resposta.raise_for_status()
                return resposta.text
            except requests.RequestException as erro:
                ultimo_erro = erro
                status = getattr(getattr(erro, "response", None), "status_code", None)
                if status is not None and status < 500 and status != 429:
                    break  # 403/404 não melhoram tentando de novo
                if tentativa < TENTATIVAS:
                    time.sleep(2**tentativa)
        raise RuntimeError(f"não foi possível baixar ({ultimo_erro})")

    # ---------- coleta ----------

    def coletar_produto(self, produto: Produto) -> Cotacao:
        for adaptador in adaptadores_para(produto):
            url = adaptador.url_de_coleta(produto)
            if not self._permitido(url):
                raise RuntimeError("bloqueado pelo robots.txt do site")
            conteudo = self._baixar(url)
            resultado = adaptador.extrair(conteudo, produto)
            if resultado:
                return Cotacao(
                    produto=produto.nome,
                    url=produto.url,
                    preco=resultado.preco,
                    preco_original=resultado.preco_original,
                    disponivel=resultado.disponivel,
                    coletado_em=datetime.now(FUSO).replace(microsecond=0),
                    fonte=adaptador.nome,
                )
        raise RuntimeError("página baixada, mas nenhum adaptador encontrou o preço")

    def coletar_todos(self) -> tuple[list[Cotacao], list[Falha]]:
        cotacoes: list[Cotacao] = []
        falhas: list[Falha] = []
        for produto in self.config.produtos:
            try:
                cotacao = self.coletar_produto(produto)
                cotacoes.append(cotacao)
                log.info("OK  %s: R$ %.2f (%s)", produto.nome, cotacao.preco, cotacao.fonte)
            except Exception as erro:  # noqa: BLE001 - um produto não derruba os outros
                falhas.append(Falha(produto.nome, str(erro)))
                log.warning("ERRO %s: %s", produto.nome, erro)
        return cotacoes, falhas
