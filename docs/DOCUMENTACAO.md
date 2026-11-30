# Price Hunter — Documentação

Atualizado em 30/11/2026.

## Ficha da ferramenta

| Campo | Preenchimento |
|---|---|
| Nome | Price Hunter (rastreador de preços) |
| Responsável | Caio — [github.com/Caioviol2](https://github.com/Caioviol2) |
| Quem usa | Uso pessoal |
| Status | Em produção |
| Última atualização | 30/11/2026 |
| Link da página | https://caioviol2.github.io/price-hunter/ |
| Automações | GitHub Actions: `Coletar preços` (agendada) e `Testes` (a cada push) |
| Acesso necessário | Conta no GitHub com permissão no repositório; bot do Telegram para alertas |

## 1. Visão geral

**O que é.** Um robô que confere o preço de produtos em lojas online duas vezes por dia e guarda o histórico.

**Para que serve.** Evita conferir preço manualmente e ajuda a comprar no momento certo. Mostra quando o preço chega ao alvo ou à mínima histórica e quando um "desconto" é falso.

**O que entra e o que sai.** Entrada: lista de produtos no `produtos.yaml` (nome, URL e preço-alvo opcional). Saídas: histórico em `data/historico.csv`, mensagens no Telegram e a página publicada no GitHub Pages.

**Fora do escopo.** Não compra nada, não faz login em lojas e não acompanha cupons ou frete. Não funciona em sites que bloqueiam robôs ou que só mostram o preço depois de executar JavaScript.

## 2. Como funciona

```mermaid
flowchart LR
    A[1. Agendamento<br/>GitHub Actions] --> B[2. Lê produtos.yaml]
    B --> C[3. Coletor baixa a página]
    C --> D[4. Adaptadores extraem o preço]
    D --> E[5. Análise compara com o histórico]
    E --> F[6. Salva CSV, alerta e publica]
```

1. O GitHub Actions dispara a coleta às 08:17 e às 19:17 (horário de São Paulo), ou na hora, pelo botão **Run workflow**.
2. O programa lê a lista de produtos e as configurações do `produtos.yaml`.
3. Para cada produto, o coletor confere o `robots.txt` do site, espera o intervalo entre requisições e baixa a página (ou a API, no caso de lojas VTEX).
4. Os adaptadores tentam extrair o preço, na ordem: JSON-LD → meta tags (tipo `auto`), ou API de catálogo (tipo `vtex`). O primeiro que encontrar vence.
5. A análise compara o preço novo com as leituras anteriores do mesmo produto e decide quais alertas gerar.
6. A leitura é adicionada ao CSV, os alertas vão para o Telegram, o histórico é salvo no repositório com um commit e a página é gerada e publicada.

**Regras de negócio.**

1. **Alvo:** alerta quando o preço fica menor ou igual ao alvo **e** a leitura anterior estava acima dele. Assim o aviso não se repete a cada coleta.
2. **Mínima histórica:** alerta quando o preço fica abaixo de todas as leituras anteriores. Exige pelo menos 3 leituras anteriores.
3. **Queda:** alerta quando o preço cai pelo menos `queda_minima_pct` (padrão 5%) em relação à leitura anterior. Não dispara se o alerta de alvo ou de mínima já cobriu a mesma queda.
4. **Voltou ao estoque:** alerta quando a leitura anterior estava indisponível e a atual está disponível.
5. **Produto indisponível** não gera alerta de preço.
6. **Falso desconto** usa os últimos 30 dias, com no mínimo 3 leituras. Na página, o aviso aparece sempre que alguma condição vale; no Telegram, só quando o preço caiu:
   - a loja mostra um preço "de", mas o preço atual é maior ou igual ao menor preço visto no período;
   - o preço "de" passa de 1% acima do maior preço cobrado no período;
   - houve alta de 10% ou mais e o preço atual ficou entre o patamar anterior e o pico, ou seja, a queda só desfaz a alta.
7. **Vários preços na mesma página** (tamanhos, vendedores): vale o menor entre os disponíveis. Se nenhum estiver disponível, vale o menor de todos, marcado como indisponível.

## 3. Como usar

1. Abra a página do produto na loja e copie a URL.
2. No seu computador, teste a leitura com `python -m rastreador testar "URL"`. Se aparecer o preço, a loja é compatível.
3. Adicione o produto no `produtos.yaml` com `nome`, `url` e, se quiser, `preco_alvo`. Use `tipo: vtex` se o teste indicar.
4. Faça commit e push do `produtos.yaml`. Também dá para editar pelo próprio site do GitHub, no ícone de lápis.
5. Aguarde a próxima coleta, ou vá em **Actions → Coletar preços → Run workflow** para rodar na hora (cerca de 1 minuto).
6. Acompanhe pela página e pelos alertas no Telegram.

**Formato de entrada.**

| Campo | Obrigatório | Tipo | Exemplo |
|---|---|---|---|
| `nome` | Sim | texto único | `Fone de ouvido` |
| `url` | Sim | http/https | `https://www.loja.com.br/fone` |
| `preco_alvo` | Não | número ou texto em reais | `199.90` ou `"R$ 199,90"` |
| `tipo` | Não | `auto` (padrão) ou `vtex` | `vtex` |

**Formato de saída** (`data/historico.csv`, uma linha por leitura):

| Coluna | Exemplo | Significado |
|---|---|---|
| `coletado_em` | `2026-11-30T19:17:05-03:00` | Data e hora da leitura (horário de SP) |
| `produto` | `Fone de ouvido` | Nome do `produtos.yaml` |
| `url` | `https://...` | Página do produto |
| `preco` | `229.90` | Preço encontrado |
| `preco_original` | `299.90` ou vazio | Preço "de", quando a loja informa |
| `disponivel` | `1` / `0` | Se havia estoque |
| `fonte` | `json-ld` | Adaptador que encontrou o preço |

**Quanto tempo leva.** Cerca de 5 a 6 segundos por produto, por causa do intervalo de cortesia entre requisições. Uma lista de 20 produtos leva uns 2 minutos.

## 4. Componentes

| Componente | Tipo | Onde fica | Função |
|---|---|---|---|
| `produtos.yaml` | Configuração | raiz do repositório | Lista de produtos e ajustes |
| Pacote `rastreador` | Python | `rastreador/` | Coleta, análise, alertas e relatório |
| `Coletar preços` | GitHub Actions | `.github/workflows/coletar.yml` | Agenda, executa, salva o histórico e publica a página |
| `Testes` | GitHub Actions | `.github/workflows/testes.yml` | Lint e testes a cada push |
| Histórico | CSV | `data/historico.csv` | Todas as leituras |
| Última execução | JSON | `data/ultima_execucao.json` | Horário, contagens e falhas da última coleta |
| Página | HTML | GitHub Pages | Painel com cartões e gráficos |
| Bot do Telegram | API externa | secrets `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID` | Entrega dos alertas |

## 5. Módulos do código

*Este projeto não usa n8n; esta seção descreve os módulos Python na ordem em que rodam.*

| # | Módulo | O que faz |
|---|---|---|
| 1 | `__main__.py` | Linha de comando: `coletar`, `relatorio` e `testar` |
| 2 | `config.py` | Lê e valida o `produtos.yaml` (URL válida, nome único, alvo numérico) |
| 3 | `coletor.py` | Baixa as páginas respeitando robots.txt, intervalo e novas tentativas |
| 4 | `adaptadores/` | `jsonld.py`, `meta_tags.py` e `vtex.py` extraem preço, preço "de" e disponibilidade |
| 5 | `precos.py` | Converte qualquer formato de preço ("R$ 1.299,90", "1299.9") em número |
| 6 | `analise.py` | Regras de alerta, falso desconto e resumo por produto |
| 7 | `historico.py` | Leitura e escrita do CSV e do JSON da última execução |
| 8 | `alertas.py` | Monta e envia a mensagem do Telegram |
| 9 | `relatorio.py` + `modelo_relatorio.html` | Gera a página do GitHub Pages |

**Tratamento de erro.** Uma falha em um produto (site fora do ar, bloqueio, preço não encontrado) não interrompe os outros. A falha é registrada em `ultima_execucao.json` e aparece na página. Erros temporários (HTTP 429 ou 5xx, timeout) têm até 3 tentativas, com espera de 2 s e depois 4 s. A execução só termina com erro se **nenhum** produto for coletado.

## 6. Implantação

1. **Criar o repositório** público no GitHub e enviar o código.
2. **Ativar o GitHub Pages**: **Settings → Pages → Source: GitHub Actions**.
3. **Permitir escrita do Actions**: **Settings → Actions → General → Workflow permissions → Read and write permissions**.
4. **Configurar o Telegram** (opcional):
   1. No Telegram, fale com o @BotFather, envie `/newbot` e guarde o token.
   2. Mande qualquer mensagem para o seu bot.
   3. Abra `https://api.telegram.org/bot<TOKEN>/getUpdates` e copie o `chat.id`.
   4. Cadastre `TELEGRAM_TOKEN` e `TELEGRAM_CHAT_ID` em **Settings → Secrets and variables → Actions**.
5. **Cadastrar produtos** no `produtos.yaml`.
6. **Testar**: em **Actions → Coletar preços → Run workflow**. O esperado é a execução verde, um commit `dados: coleta de ...` e a página no ar.

| Variável | Valor em produção |
|---|---|
| `TELEGRAM_TOKEN` | secret do repositório |
| `TELEGRAM_CHAT_ID` | secret do repositório |
| Horário da coleta | `cron: "17 11,22 * * *"` (UTC) em `coletar.yml` |

## 7. Manutenção

- **Alterações comuns:**
  - Mudar o horário: editar o `cron` em `coletar.yml`. Ele usa UTC; São Paulo é UTC−3.
  - Mudar a sensibilidade dos alertas: `queda_minima_pct` no `produtos.yaml`.
  - Mudar a janela e os limites do falso desconto: as constantes `JANELA_DIAS`, `MIN_LEITURAS` e `ALTA_SUSPEITA_PCT` em `analise.py`.
  - Suportar uma loja nova: criar `adaptadores/minha_loja.py` herdando de `Adaptador` e registrar em `adaptadores/__init__.py`. Junto, adicionar uma página de exemplo em `tests/fixtures/` e um teste.
- **Rotina de verificação:** uma vez por semana, olhar a seção "Falhas na última coleta" da página e a aba Actions.
- **Antes de alterar:** rodar `pytest` e `ruff check .` localmente.
- **Depois de alterar:** atualizar esta documentação e o histórico de versões.

## 8. Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| "nenhum adaptador encontrou o preço" | A página não publica JSON-LD nem meta tags, ou monta o preço com JavaScript | Testar com `--tipo vtex`; se não resolver, criar um adaptador específico |
| "bloqueado pelo robots.txt do site" | O site proíbe robôs nessa página | Escolher outra loja. Desligar `respeitar_robots` é possível, mas não é recomendado |
| "HTTP 403" | O site bloqueia IPs de datacenter, como os do GitHub | Funciona localmente, mas não no Actions; trocar de loja |
| Coleta não roda no horário | O GitHub atrasa agendamentos em horários de pico ou pausa repositórios sem atividade há 60 dias | Rodar manualmente; qualquer commit reativa o agendamento |
| Erro ao fazer push do histórico | Workflow sem permissão de escrita | Implantação, passo 3 |
| Página não atualiza | Pages não configurado para "GitHub Actions" | Implantação, passo 2 |
| Nenhum alerta chega | Secrets ausentes ou chat errado | Conferir os secrets; o log da execução mostra "Telegram não configurado" ou o status HTTP |
| Preço errado (ex.: 129900) | Formato de preço incomum | Adicionar o caso em `tests/test_precos.py` e ajustar `precos.py` |

## 9. Segurança e limites

- **Acesso:** a página e o histórico são públicos, porque o repositório é público. Não cadastre nada que não possa ficar visível.
- **Dados sensíveis:** só são armazenados preços públicos e as URLs dos produtos. Não há login em lojas nem dados pessoais.
- **Credenciais:** o token do Telegram fica apenas nos secrets do GitHub e nunca vai para o código. O log de erro do Telegram mostra só o status HTTP, porque a URL da API contém o token.
- **Página gerada:** todo texto vindo do `produtos.yaml` ou das lojas passa por escape de HTML antes de entrar na página e na mensagem do Telegram. Isso evita injeção de HTML ou script.
- **Leitura de JSON-LD:** blocos inválidos são ignorados e nenhum conteúdo das lojas é executado.
- **Limites:** intervalo de 5 s por domínio, timeout de 20 s, 3 tentativas. O GitHub Actions gratuito tem minutos de sobra para esse uso.
- **Riscos conhecidos:**
  - Lojas podem mudar o HTML ou bloquear robôs. A falha aparece na página e não derruba os outros produtos.
  - O histórico em CSV cresce cerca de 150 bytes por leitura; 20 produtos em um ano dão uns 2 MB.

## 10. Referência técnica

**Comandos**

| Comando | O que faz |
|---|---|
| `python -m rastreador coletar` | Coleta, salva o histórico, envia alertas |
| `python -m rastreador coletar --sem-alertas` | Coleta sem mandar nada ao Telegram |
| `python -m rastreador relatorio` | Gera `site/index.html` |
| `python -m rastreador testar URL [--tipo vtex] [--ignorar-robots]` | Mostra o que cada adaptador encontra na URL |
| `--config caminho.yaml` / `-v` | Outro arquivo de configuração / log detalhado |

**Fontes e campos usados.**

- **JSON-LD** (`<script type="application/ld+json">`): objetos com `@type: Product`, inclusive dentro de `@graph`. Usa `offers.price`, `offers.lowPrice` (AggregateOffer) ou `priceSpecification.price`, e `offers.availability` (`InStock`, `OutOfStock` etc.).
- **Meta tags:** `product:price:amount`, `og:price:amount`, `product:sale_price:amount` e qualquer elemento com `itemprop="price"`.
- **VTEX:** `GET /api/catalog_system/pub/products/search/{slug}/p`. Para cada `items[].sellers[].commertialOffer`, usa `Price` (preço atual), `ListPrice` (preço "de") e `AvailableQuantity` (estoque).

**Constantes e parâmetros.**

| Nome | Valor | Onde | Efeito |
|---|---|---|---|
| `intervalo_segundos` | 5 | `produtos.yaml` | Pausa entre requisições ao mesmo domínio |
| `queda_minima_pct` | 5 | `produtos.yaml` | Queda mínima para alerta |
| `respeitar_robots` | true | `produtos.yaml` | Obedece ao robots.txt |
| `timeout_segundos` | 20 | `produtos.yaml` | Tempo máximo por requisição |
| `TENTATIVAS` | 3 | `coletor.py` | Tentativas por requisição |
| `JANELA_DIAS` | 30 | `analise.py` | Período do "mínimo recente" e do falso desconto |
| `MIN_LEITURAS` | 3 | `analise.py` | Histórico mínimo para comparar |
| `ALTA_SUSPEITA_PCT` | 10 | `analise.py` | Alta que caracteriza "subiu para depois cair" |

**Glossário.**

- **Adaptador:** classe que sabe ler o preço de um tipo de página.
- **JSON-LD:** bloco de dados estruturados (padrão schema.org) que as lojas publicam para buscadores.
- **robots.txt:** arquivo em que o site diz quais páginas robôs podem acessar.
- **Preço "de":** preço cheio que a loja mostra riscado ao lado do promocional.
- **VTEX:** plataforma de e-commerce usada por muitas lojas brasileiras.
- **SKU:** variação de um produto (tamanho, cor).
- **Git scraping:** técnica de salvar dados coletados como commits no próprio repositório.

## Histórico de versões

| Versão | Data | Autor | O que mudou |
|---|---|---|---|
| 1.0 | 30/11/2026 | Caio | Versão inicial |
