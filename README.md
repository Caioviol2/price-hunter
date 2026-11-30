# Price Hunter: rastreador de preços

[![Testes](https://github.com/Caioviol2/price-hunter/actions/workflows/testes.yml/badge.svg)](https://github.com/Caioviol2/price-hunter/actions/workflows/testes.yml)
[![Coletar preços](https://github.com/Caioviol2/price-hunter/actions/workflows/coletar.yml/badge.svg)](https://github.com/Caioviol2/price-hunter/actions/workflows/coletar.yml)

Acompanha o preço de produtos em lojas online, guarda o histórico, avisa no Telegram quando vale a pena comprar e **detecta promoções falsas**, como as da Black Friday em que o preço sobe antes de "cair".

Roda sozinho, duas vezes por dia, no GitHub Actions, sem servidor e sem custo. O resultado vira uma página publicada no GitHub Pages.

**Página ao vivo:** https://caioviol2.github.io/price-hunter/

## O que ele faz

- **Coleta** o preço de qualquer loja que publique dados estruturados (JSON-LD/schema.org, padrão usado pela maioria dos e-commerces) e de lojas VTEX pela API pública de catálogo.
- **Guarda o histórico** em CSV versionado no próprio repositório: cada commit de coleta mostra exatamente o que mudou.
- **Alerta no Telegram** quando:
  - 🎯 o preço chega ao alvo que você definiu;
  - 📉 bate o menor preço já registrado;
  - ⬇️ cai mais que X% entre duas leituras;
  - 📦 o produto volta ao estoque;
  - ⚠️ a promoção parece falsa.
- **Detecta falso desconto** com três regras:
  1. a loja anuncia desconto, mas o preço já foi igual ou menor nos últimos 30 dias;
  2. o preço "de" nunca foi cobrado de verdade nesse período;
  3. o preço subiu 10% ou mais e o "desconto" de hoje só desfaz esse aumento.
- **Publica um painel** com o preço atual, mínimo, máximo e gráfico do histórico de cada produto.

## Arquitetura

```mermaid
flowchart LR
    A[GitHub Actions<br/>2x por dia] --> B[produtos.yaml]
    B --> C[Coletor<br/>robots.txt + intervalo + retry]
    C --> D{Adaptadores}
    D -->|HTML| E[JSON-LD]
    D -->|HTML| F[Meta tags]
    D -->|API| G[VTEX]
    E & F & G --> H[Análise<br/>alertas + falso desconto]
    H --> I[(data/historico.csv)]
    H --> J[Telegram]
    I --> K[Relatório HTML]
    K --> L[GitHub Pages]
```

Cada loja ou formato é um **adaptador** independente (`rastreador/adaptadores/`). Para suportar uma loja nova, basta criar uma classe com o método `extrair` e registrá-la, sem mexer no resto do código.

## Como rodar localmente

```bash
git clone https://github.com/Caioviol2/price-hunter.git
cd price-hunter
python -m venv .venv
.venv\Scripts\activate          # Windows (no Linux/Mac: source .venv/bin/activate)
pip install -r requirements-dev.txt

# 1. Testar se conseguimos ler o preço de uma página
python -m rastreador testar "https://www.loja.com.br/produto"

# 2. Cadastrar o produto em produtos.yaml e coletar
python -m rastreador coletar

# 3. Gerar a página (abre site/index.html no navegador)
python -m rastreador relatorio

# Testes automatizados
pytest
```

## Configuração

Edite o `produtos.yaml`:

```yaml
produtos:
  - nome: Fone de ouvido
    url: https://www.loja.com.br/fone-de-ouvido
    preco_alvo: 199.90
  - nome: Tênis de corrida
    url: https://www.loja-vtex.com.br/tenis-de-corrida/p
    tipo: vtex
```

Para receber alertas, crie um bot com o [@BotFather](https://t.me/BotFather) e cadastre em **Settings → Secrets and variables → Actions**:

| Secret | Valor |
|---|---|
| `TELEGRAM_TOKEN` | token do bot |
| `TELEGRAM_CHAT_ID` | id do seu chat com o bot |

## Estrutura

```
price-hunter/
├── produtos.yaml              # o que acompanhar
├── rastreador/
│   ├── adaptadores/           # um arquivo por forma de ler preço
│   ├── coletor.py             # download com robots.txt, intervalo e retry
│   ├── analise.py             # regras de alerta e falso desconto
│   ├── historico.py           # leitura e escrita do CSV
│   ├── alertas.py             # Telegram
│   ├── relatorio.py           # página HTML
│   └── __main__.py            # linha de comando
├── tests/                     # 49 testes, sem acesso à internet
├── data/historico.csv         # histórico (atualizado pelo Actions)
├── docs/DOCUMENTACAO.md       # documentação completa
└── .github/workflows/         # coleta agendada + CI
```

## Coleta responsável

- Respeita o `robots.txt` de cada site.
- Espera 5 segundos entre requisições ao mesmo domínio.
- Faz no máximo duas coletas por dia por produto.
- Só lê informação pública de preço, sem login e sem dados pessoais.

## Tecnologias

Python 3.12 · requests · BeautifulSoup · PyYAML · pytest · Ruff · GitHub Actions · GitHub Pages · Chart.js

## Documentação

A documentação completa (funcionamento, implantação, manutenção, solução de problemas e referência técnica) está em [`docs/DOCUMENTACAO.md`](docs/DOCUMENTACAO.md).

## Licença

MIT
