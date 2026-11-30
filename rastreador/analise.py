"""Regras de negócio: quando alertar e quando desconfiar de uma promoção."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from rastreador.modelos import Alerta, Cotacao, Produto
from rastreador.precos import formatar_brl

JANELA_DIAS = 30  # período usado para "menor preço recente" e falso desconto
MIN_LEITURAS = 3  # quantas leituras antigas precisamos para comparar com segurança
ALTA_SUSPEITA_PCT = 10.0  # alta que, se desfeita depois, vira "desconto de mentira"


def _pct(de: float, para: float) -> float:
    return (para - de) / de * 100 if de else 0.0


def _janela(anteriores: list[Cotacao], referencia: datetime) -> list[Cotacao]:
    inicio = referencia - timedelta(days=JANELA_DIAS)
    return [c for c in anteriores if c.coletado_em >= inicio]


def sinais_de_falso_desconto(atual: Cotacao, anteriores: list[Cotacao]) -> list[str]:
    """Procura sinais de que o 'desconto' de hoje não é real.

    `anteriores` são as leituras antes da atual, em ordem cronológica.
    """
    recentes = _janela(anteriores, atual.coletado_em)
    if len(recentes) < MIN_LEITURAS:
        return []

    precos = [c.preco for c in recentes]
    menor, maior = min(precos), max(precos)
    sinais: list[str] = []

    # 1) Loja diz que está em promoção, mas o preço já foi igual ou menor.
    if atual.preco_original and atual.preco < atual.preco_original and atual.preco >= menor:
        sinais.append(
            f"A loja anuncia desconto, mas o preço já esteve em {formatar_brl(menor)} "
            f"nos últimos {JANELA_DIAS} dias."
        )

    # 2) O preço "de" nunca foi cobrado de verdade.
    if atual.preco_original and atual.preco_original > maior * 1.01:
        sinais.append(
            f"O preço \"de\" ({formatar_brl(atual.preco_original)}) é maior que qualquer "
            f"preço cobrado nos últimos {JANELA_DIAS} dias (máximo {formatar_brl(maior)})."
        )

    # 3) Subiu e depois "caiu" de volta: o desconto só desfaz o aumento.
    pico = precos.index(maior)
    antes_do_pico = precos[:pico]
    if antes_do_pico:
        base = min(antes_do_pico)
        alta = _pct(base, maior)
        if alta >= ALTA_SUSPEITA_PCT and base <= atual.preco < maior:
            sinais.append(
                f"O preço subiu {alta:.0f}% (de {formatar_brl(base)} para {formatar_brl(maior)}) "
                f"e voltou: a queda de hoje só desfaz esse aumento."
            )

    return sinais


def avaliar(
    produto: Produto,
    atual: Cotacao,
    anteriores: list[Cotacao],
    queda_minima_pct: float,
) -> list[Alerta]:
    """Decide quais alertas a leitura atual gera.

    Os alertas disparam na *mudança* (ex.: quando o preço cruza o alvo), não
    toda vez que a condição é verdadeira, para não repetir a mesma mensagem
    a cada coleta.
    """
    def alerta(tipo: str, mensagem: str) -> Alerta:
        return Alerta(produto=produto.nome, tipo=tipo, mensagem=mensagem, url=produto.url)

    alertas: list[Alerta] = []
    ultimo = anteriores[-1] if anteriores else None
    preco = atual.preco

    if ultimo and not ultimo.disponivel and atual.disponivel:
        alertas.append(alerta("voltou", f"Voltou ao estoque por {formatar_brl(preco)}."))

    if not atual.disponivel:
        return alertas

    alvo = produto.preco_alvo
    if alvo and preco <= alvo and (ultimo is None or ultimo.preco > alvo):
        alertas.append(
            alerta("alvo", f"Chegou ao preço-alvo: {formatar_brl(preco)} (alvo {formatar_brl(alvo)}).")
        )

    if len(anteriores) >= MIN_LEITURAS:
        menor_historico = min(c.preco for c in anteriores)
        if preco < menor_historico:
            alertas.append(
                alerta(
                    "minima",
                    f"Menor preço já registrado: {formatar_brl(preco)} "
                    f"(antes, o mínimo era {formatar_brl(menor_historico)}).",
                )
            )

    if ultimo and preco < ultimo.preco:
        queda = -_pct(ultimo.preco, preco)
        ja_avisado = any(a.tipo in ("alvo", "minima") for a in alertas)
        if queda >= queda_minima_pct and not ja_avisado:
            alertas.append(
                alerta("queda", f"Caiu {queda:.1f}%: de {formatar_brl(ultimo.preco)} para {formatar_brl(preco)}.")
            )
        for sinal in sinais_de_falso_desconto(atual, anteriores):
            alertas.append(alerta("suspeito", f"Promoção suspeita. {sinal}"))

    return alertas


@dataclass
class Resumo:
    """Tudo que o relatório precisa saber sobre um produto."""

    produto: Produto
    atual: Cotacao | None
    minimo: float | None = None
    maximo: float | None = None
    minimo_recente: float | None = None
    variacao_pct: float | None = None  # em relação à leitura anterior
    serie: list[tuple[str, float]] = field(default_factory=list)
    sinais: list[str] = field(default_factory=list)

    @property
    def no_alvo(self) -> bool:
        return bool(
            self.atual
            and self.atual.disponivel
            and self.produto.preco_alvo
            and self.atual.preco <= self.produto.preco_alvo
        )

    @property
    def na_minima(self) -> bool:
        if not self.atual or self.minimo is None:
            return False
        return self.atual.preco <= self.minimo and len(self.serie) > MIN_LEITURAS


def resumir(produtos: list[Produto], historico: dict[str, list[Cotacao]]) -> list[Resumo]:
    resumos: list[Resumo] = []
    for produto in produtos:
        leituras = historico.get(produto.nome, [])
        if not leituras:
            resumos.append(Resumo(produto=produto, atual=None))
            continue

        atual, anteriores = leituras[-1], leituras[:-1]
        precos = [c.preco for c in leituras]
        recentes = _janela(leituras, atual.coletado_em)
        resumos.append(
            Resumo(
                produto=produto,
                atual=atual,
                minimo=min(precos),
                maximo=max(precos),
                minimo_recente=min(c.preco for c in recentes),
                variacao_pct=_pct(anteriores[-1].preco, atual.preco) if anteriores else None,
                serie=[(c.coletado_em.isoformat(), c.preco) for c in leituras],
                sinais=sinais_de_falso_desconto(atual, anteriores),
            )
        )
    return resumos
