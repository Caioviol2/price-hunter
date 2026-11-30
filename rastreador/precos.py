"""Conversão de textos de preço ("R$ 1.299,90", "1299.9") para número."""

from __future__ import annotations

import re

_SO_NUMERO = re.compile(r"[^\d.,]")


def para_numero(valor: object) -> float | None:
    """Converte um preço em qualquer formato comum para float.

    Regras:
    - números (int/float) passam direto;
    - com vírgula e ponto, o separador que aparece por último é o decimal
      ("1.299,90" -> 1299.9 e "1,299.90" -> 1299.9);
    - só com vírgula, ela é o decimal ("129,90" -> 129.9);
    - só com ponto, ele é separador de milhar se vier seguido de exatamente
      3 dígitos ("1.299" -> 1299.0); caso contrário é decimal ("129.9").
    Retorna None se não houver número válido.
    """
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor) if valor >= 0 else None

    texto = _SO_NUMERO.sub("", str(valor))
    if not any(c.isdigit() for c in texto):
        return None

    tem_virgula = "," in texto
    tem_ponto = "." in texto

    if tem_virgula and tem_ponto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif tem_virgula:
        partes = texto.split(",")
        texto = "".join(partes[:-1]) + "." + partes[-1]
    elif tem_ponto:
        partes = texto.split(".")
        if len(partes) > 2 or len(partes[-1]) == 3:
            texto = "".join(partes)

    try:
        return round(float(texto), 2)
    except ValueError:
        return None


def formatar_brl(valor: float | None) -> str:
    """1299.9 -> 'R$ 1.299,90'."""
    if valor is None:
        return "—"
    inteiro = f"{valor:,.2f}"  # 1,299.90
    return "R$ " + inteiro.replace(",", "X").replace(".", ",").replace("X", ".")
