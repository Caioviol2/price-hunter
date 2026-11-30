import pytest

from rastreador.precos import formatar_brl, para_numero


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("R$ 1.299,90", 1299.9),
        ("1.299,90", 1299.9),
        ("1,299.90", 1299.9),
        ("129,90", 129.9),
        ("129.90", 129.9),
        ("1299.9", 1299.9),
        ("1.299", 1299.0),
        ("1.299.000", 1299000.0),
        ("R$ 89", 89.0),
        (249.9, 249.9),
        (100, 100.0),
    ],
)
def test_converte_formatos_comuns(entrada, esperado):
    assert para_numero(entrada) == esperado


@pytest.mark.parametrize("entrada", [None, "", "grátis", "R$", True, -10])
def test_entradas_invalidas_viram_none(entrada):
    assert para_numero(entrada) is None


def test_formatar_brl():
    assert formatar_brl(1299.9) == "R$ 1.299,90"
    assert formatar_brl(5) == "R$ 5,00"
    assert formatar_brl(None) == "—"
