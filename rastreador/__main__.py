"""Linha de comando do rastreador.

    python -m rastreador coletar        coleta os preços, salva e envia alertas
    python -m rastreador relatorio      gera a página site/index.html
    python -m rastreador testar URL     mostra o que cada adaptador acha numa URL
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime

from rastreador import alertas, analise, config, historico, relatorio
from rastreador.coletor import FUSO, Coletor
from rastreador.modelos import Produto

log = logging.getLogger("rastreador")


def cmd_coletar(args: argparse.Namespace) -> int:
    cfg = config.carregar(args.config)
    if not cfg.produtos:
        log.warning("Nenhum produto no %s. Nada a coletar.", args.config)
        return 0

    anteriores = historico.por_produto(historico.carregar())
    cotacoes, falhas = Coletor(cfg).coletar_todos()

    novos_alertas = []
    por_nome = {p.nome: p for p in cfg.produtos}
    for cotacao in cotacoes:
        novos_alertas += analise.avaliar(
            por_nome[cotacao.produto],
            cotacao,
            anteriores.get(cotacao.produto, []),
            cfg.queda_minima_pct,
        )

    historico.adicionar(cotacoes)
    historico.salvar_execucao(
        {
            "executado_em": datetime.now(FUSO).replace(microsecond=0).isoformat(),
            "coletados": len(cotacoes),
            "falhas": [{"produto": f.produto, "motivo": f.motivo} for f in falhas],
            "alertas": len(novos_alertas),
        }
    )

    if not args.sem_alertas:
        alertas.enviar(novos_alertas)

    log.info("Coleta concluída: %d ok, %d falha(s), %d alerta(s).", len(cotacoes), len(falhas), len(novos_alertas))
    # Só falha o processo se NADA foi coletado (ex.: site fora do ar para todos).
    return 1 if falhas and not cotacoes else 0


def cmd_relatorio(args: argparse.Namespace) -> int:
    cfg = config.carregar(args.config)
    resumos = analise.resumir(cfg.produtos, historico.por_produto(historico.carregar()))
    destino = relatorio.gerar(resumos, historico.carregar_execucao())
    log.info("Relatório gerado em %s", destino)
    return 0


def cmd_testar(args: argparse.Namespace) -> int:
    """Ajuda a cadastrar produto novo: mostra se conseguimos ler o preço."""
    from rastreador.adaptadores import adaptadores_para

    cfg = config.Configuracao(produtos=[], respeitar_robots=not args.ignorar_robots)
    coletor = Coletor(cfg)
    produto = Produto(nome="teste", url=args.url, tipo=args.tipo)

    algum = False
    for adaptador in adaptadores_para(produto):
        try:
            url = adaptador.url_de_coleta(produto)
            if not coletor._permitido(url):
                print(f"[{adaptador.nome}] bloqueado pelo robots.txt")
                continue
            resultado = adaptador.extrair(coletor._baixar(url), produto)
        except Exception as erro:  # noqa: BLE001
            print(f"[{adaptador.nome}] erro: {erro}")
            continue
        if resultado:
            algum = True
            print(
                f"[{adaptador.nome}] preço R$ {resultado.preco:.2f} | "
                f"de: {resultado.preco_original} | disponível: {resultado.disponivel}"
            )
        else:
            print(f"[{adaptador.nome}] não encontrou preço")

    if not algum and args.tipo == "auto":
        print("\nDica: se a loja for VTEX (URL terminando em /p), tente --tipo vtex.")
    return 0 if algum else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rastreador", description="Rastreador de preços")
    parser.add_argument("--config", default=config.ARQUIVO_PADRAO, help="caminho do produtos.yaml")
    parser.add_argument("-v", "--verbose", action="store_true", help="mostra mais detalhes")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_coletar = sub.add_parser("coletar", help="coleta preços, salva histórico e alerta")
    p_coletar.add_argument("--sem-alertas", action="store_true", help="não envia nada ao Telegram")
    p_coletar.set_defaults(func=cmd_coletar)

    sub.add_parser("relatorio", help="gera a página HTML").set_defaults(func=cmd_relatorio)

    p_testar = sub.add_parser("testar", help="testa a leitura de preço de uma URL")
    p_testar.add_argument("url")
    p_testar.add_argument("--tipo", default="auto", choices=["auto", "vtex"])
    p_testar.add_argument("--ignorar-robots", action="store_true")
    p_testar.set_defaults(func=cmd_testar)

    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
    )
    try:
        return args.func(args)
    except config.ErroDeConfiguracao as erro:
        log.error("Configuração inválida: %s", erro)
        return 2


if __name__ == "__main__":
    sys.exit(main())
