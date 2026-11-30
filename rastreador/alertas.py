"""Envio de alertas pelo Telegram.

Configure duas variáveis de ambiente (no GitHub, como *secrets*):
    TELEGRAM_TOKEN    token do bot, dado pelo @BotFather
    TELEGRAM_CHAT_ID  id do chat que recebe as mensagens

Sem elas, os alertas são só impressos no terminal (útil para testar).
"""

from __future__ import annotations

import html
import logging
import os
from collections import defaultdict

import requests

from rastreador.modelos import Alerta

log = logging.getLogger(__name__)

ICONES = {
    "alvo": "🎯",
    "minima": "📉",
    "queda": "⬇️",
    "voltou": "📦",
    "suspeito": "⚠️",
}


def montar_mensagem(alertas: list[Alerta]) -> str:
    """Uma mensagem só, agrupada por produto, em HTML simples do Telegram."""
    grupos: dict[str, list[Alerta]] = defaultdict(list)
    for a in alertas:
        grupos[a.produto].append(a)

    blocos = ["<b>Rastreador de preços</b>"]
    for produto, itens in grupos.items():
        linhas = [f'<b><a href="{html.escape(itens[0].url)}">{html.escape(produto)}</a></b>']
        linhas += [f"{ICONES.get(a.tipo, '•')} {html.escape(a.mensagem)}" for a in itens]
        blocos.append("\n".join(linhas))
    return "\n\n".join(blocos)


def enviar(alertas: list[Alerta]) -> bool:
    if not alertas:
        return False

    mensagem = montar_mensagem(alertas)
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        log.info("Telegram não configurado; alertas abaixo:\n%s", mensagem)
        return False

    resposta = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": mensagem,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        },
        timeout=20,
    )
    if not resposta.ok:
        # Não mostramos a URL (ela contém o token), só o status.
        log.error("Falha ao enviar para o Telegram: HTTP %s", resposta.status_code)
        return False
    return True
