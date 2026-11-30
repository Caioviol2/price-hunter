"""Gera a página site/index.html, publicada no GitHub Pages."""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from string import Template

from rastreador.analise import Resumo
from rastreador.config import RAIZ
from rastreador.precos import formatar_brl

PASTA_SITE = RAIZ / "site"
MODELO = Template((Path(__file__).parent / "modelo_relatorio.html").read_text(encoding="utf-8"))


def _e(texto: object) -> str:
    return html.escape(str(texto), quote=True)


def _selos(r: Resumo) -> str:
    selos = []
    if r.atual and not r.atual.disponivel:
        selos.append('<span class="selo selo-neutro">● Indisponível</span>')
    if r.no_alvo:
        selos.append('<span class="selo selo-bom">✓ No preço-alvo</span>')
    if r.na_minima:
        selos.append('<span class="selo selo-bom">↓ Menor preço registrado</span>')
    if r.sinais:
        selos.append('<span class="selo selo-alerta">! Promoção suspeita</span>')
    return "".join(selos)


def _variacao(r: Resumo) -> str:
    if r.variacao_pct is None or abs(r.variacao_pct) < 0.05:
        return '<span class="variacao">sem mudança</span>'
    seta, classe = ("▼", "desceu") if r.variacao_pct < 0 else ("▲", "subiu")
    return f'<span class="variacao {classe}">{seta} {abs(r.variacao_pct):.1f}% desde a última leitura</span>'


def _cartao(i: int, r: Resumo) -> str:
    nome = f'<a href="{_e(r.produto.url)}" target="_blank" rel="noopener">{_e(r.produto.nome)}</a>'
    if not r.atual:
        return (
            f'<article class="cartao"><h2>{nome}</h2>'
            f'<p class="loja">{_e(r.produto.loja)}</p>'
            '<p class="vazio">Ainda sem leituras. Aparece aqui depois da próxima coleta.</p></article>'
        )

    sinais = "".join(f"<li>{_e(s)}</li>" for s in r.sinais)
    alvo = formatar_brl(r.produto.preco_alvo) if r.produto.preco_alvo else "—"
    return f"""
<article class="cartao">
  <div class="topo">
    <div><h2>{nome}</h2><p class="loja">{_e(r.produto.loja)}</p></div>
    <div class="selos">{_selos(r)}</div>
  </div>
  <p class="preco">{formatar_brl(r.atual.preco)}</p>
  {_variacao(r)}
  <dl class="numeros">
    <div><dt>Mínimo</dt><dd>{formatar_brl(r.minimo)}</dd></div>
    <div><dt>Máximo</dt><dd>{formatar_brl(r.maximo)}</dd></div>
    <div><dt>Mín. 30 dias</dt><dd>{formatar_brl(r.minimo_recente)}</dd></div>
    <div><dt>Alvo</dt><dd>{alvo}</dd></div>
  </dl>
  {f'<ul class="sinais">{sinais}</ul>' if sinais else ''}
  <div class="grafico">
    <canvas id="grafico-{i}" role="img" aria-label="Histórico de preço de {_e(r.produto.nome)}"></canvas>
  </div>
</article>"""


def _tabela(resumos: list[Resumo]) -> str:
    linhas = []
    for r in resumos:
        atual = r.atual
        linhas.append(
            "<tr>"
            f"<td>{_e(r.produto.nome)}</td>"
            f"<td>{formatar_brl(atual.preco) if atual else '—'}</td>"
            f"<td>{formatar_brl(r.minimo)}</td>"
            f"<td>{formatar_brl(r.maximo)}</td>"
            f"<td>{formatar_brl(r.produto.preco_alvo)}</td>"
            f"<td>{len(r.serie)}</td>"
            f"<td>{_e(atual.coletado_em.strftime('%d/%m/%Y %H:%M')) if atual else '—'}</td>"
            "</tr>"
        )
    return "".join(linhas)


def gerar(resumos: list[Resumo], execucao: dict, pasta: Path = PASTA_SITE) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)

    dados_graficos = [
        {"id": f"grafico-{i}", "serie": r.serie, "alvo": r.produto.preco_alvo}
        for i, r in enumerate(resumos)
        if r.atual
    ]
    # "</" quebraria a tag <script>; escapamos para ficar seguro.
    json_graficos = json.dumps(dados_graficos, ensure_ascii=False).replace("</", "<\\/")

    falhas = execucao.get("falhas") or []
    aviso_falhas = ""
    if falhas:
        itens = "".join(f"<li><b>{_e(f['produto'])}</b>: {_e(f['motivo'])}</li>" for f in falhas)
        aviso_falhas = f'<section class="falhas"><h2>Falhas na última coleta</h2><ul>{itens}</ul></section>'

    ultima = execucao.get("executado_em")
    quando = datetime.fromisoformat(ultima).strftime("%d/%m/%Y às %H:%M") if ultima else "ainda não executado"

    pagina = MODELO.substitute(
        atualizado=_e(quando),
        total=len(resumos),
        no_alvo=sum(r.no_alvo for r in resumos),
        suspeitos=sum(bool(r.sinais) for r in resumos),
        cartoes="".join(_cartao(i, r) for i, r in enumerate(resumos))
        or '<p class="vazio">Nenhum produto cadastrado no produtos.yaml.</p>',
        tabela=_tabela(resumos),
        falhas=aviso_falhas,
        dados=json_graficos,
    )
    destino = pasta / "index.html"
    destino.write_text(pagina, encoding="utf-8")
    return destino
