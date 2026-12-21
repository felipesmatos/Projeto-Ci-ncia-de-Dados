# 🛣️ Acidentes nas Rodovias Federais · Pipeline de Dados Abertos da PRF

O acidente está publicado — a pergunta é se a chuva concentra mais vítimas do que o sol.

Pipeline de dados para os acidentes registrados pela Polícia Rodoviária Federal nas rodovias federais (base DATATRAN). A finalidade da pesquisa é saber se existem mais acidentes com vítimas em clima chuvoso do que em clima com sol. Construído na disciplina Introdução à Ciência de Dados.

## 🎯 Contexto

A cada ano, a PRF registra dezenas de milhares de ocorrências nas BRs. A base é pública, no [portal de dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), mas chega em ZIP hospedado no Google Drive: CSV em Latin-1, separado por `;`, com 30 colunas e sem contrato de qualidade.

O arquivo `datatran2025.csv` tem **72.530** linhas: o cabeçalho entra nessa conta e o arquivo termina com quebra de linha. São **72.529** registros, nas **27** UFs, de 1º de janeiro a 31 de dezembro de 2025. O pipeline não analisa as 30 colunas. Ele entrega um recorte com contrato, em Parquet, para uma comparação:

**Existem mais acidentes com vítimas quando o clima é chuvoso do que quando há sol?**

Na camada trusted, essa pergunta usa três rótulos já publicados pela PRF:

| Lado da comparação | Regra |
|---|---|
| Clima chuvoso | `condicao_metereologica = chuva` |
| Clima com sol | `condicao_metereologica = sol` |
| Acidente com vítimas | `classificacao_acidente` diferente de `sem vítimas` — entra `com vítimas feridas` e `com vítimas fatais` |

`céu claro`, `garoa/chuvisco`, `nublado`, `nevoeiro/neblina`, `vento` e `ignorado` ficam de fora dessa comparação: não são nem `chuva` nem `sol`. `céu claro` é a condição mais comum e mesmo assim não entra no grupo do sol. A decisão está em `analises/exploracao.qmd`, tomada com janeiro a novembro, antes de abrir dezembro.

**Em dezembro de 2025, a chuva teve mais acidentes com vítimas em números absolutos.** Foram 675 de 797 ocorrências na chuva (84,69%) e 369 de 431 no sol (85,61%). A diferença de −0,92 ponto percentual na taxa tem intervalo de 95% de −4,97 a +3,23 p.p. Os registros permitem descrever a carga de atendimento. Para estimar risco por viagem, faltaria medir o tráfego em cada condição.

Consulte o [relatório da Etapa 3 em PDF](analises/relatorio.pdf) ou a [versão HTML](analises/relatorio.html). Após clonar o projeto, abra [painel/painel.html](painel/painel.html) no navegador. Os arquivos do painel e os [resultados da análise](analises/resultados.json) estão no repositório. Para recalculá-los, siga a sequência abaixo.

## ⚡ Reprodutibilidade

Os CSV, ZIP e Parquet **não vão para o Git** (veja `.gitignore`). Clonar o repositório não traz a base: a primeira execução baixa o arquivo no portal. Rode os comandos na raiz do projeto — os scripts gravam em `./data`.

```bash
git clone https://github.com/felipesmatos/Projeto-Ci-ncia-de-Dados.git
cd Projeto-Ci-ncia-de-Dados

uv sync

uv run python src/ingest.py
uv run quarto render analises/diagnostico.qmd
uv run python src/transform.py
uv run quarto render analises/exploracao.qmd
uv run python src/model.py
uv run python src/analise.py
uv run python src/catalogo.py
uv run python src/painel.py
uv run quarto render analises/relatorio.qmd
```

Instale o [Quarto CLI](https://quarto.org/docs/get-started/) e deixe o comando `quarto` disponível no PATH antes de renderizar. O projeto usa o Quarto externo ao `uv sync`. A renderização foi validada com Quarto 1.11.9 e o compilador Typst que o acompanha. O `_quarto.yml` fixa `execute-dir: project` para ler os dados a partir da raiz.

Com a trusted e a gold já geradas, basta rodar os quatro últimos comandos para atualizar a Etapa 3. Para executar os testes, use `uv run python -m unittest discover -s tests -v`. Os testes de integração usam os Parquet locais. A fonte dispensa chaves e arquivo `.env`.

No PowerShell, se o ambiente já estiver instalado em `.venv` e `uv` estiver fora do PATH, substitua `uv run python` por `.\.venv\Scripts\python.exe` nos comandos Python.

**Reexecutar a coleta é seguro.** O `ingest` grava o CSV na primeira vez e, nas seguintes, só anexa ocorrências cujo `id` ainda não está no arquivo. Linhas já gravadas permanecem byte a byte. Se o portal republicar uma correção com o mesmo `id`, a versão antiga continua — a chave impede duplicata, e também impede atualizar a linha.

**Reexecutar o `transform` regrava** os Parquet de `data/trusted/` e `data/quarentena/`. Essa camada não é append-only. **Reexecutar o `model.py` regrava** `data/gold/`. Apagar a pasta e rodar de novo produz as mesmas tabelas.

Na carga de 2025 o `transform` produziu:

| Destino | Linhas | O que é |
|---|---:|---|
| `data/trusted/acidentes_prf2025.parquet` | 72.479 | Base que passou no contrato |
| `data/quarentena/rejeitados_prf2025.parquet` | 49 | Acidentes extremos (`mortos > 6` ou `feridos > 13`) |
| fora das duas | 1 | Ocorrência com condição `neve`, excluída antes da quarentena |

## Etapa 3 · Análise, catálogo, painel e relatório

### Análise da parte guardada

[`src/analise.py`](src/analise.py) lê diretamente a trusted de 1º a 31 de dezembro de 2025. As previsões vêm da seção 5 de [exploracao.qmd](analises/exploracao.qmd). Para as duas primeiras hipóteses, a diferença é chuva menos sol. Na terceira, cada UF com pelo menos um acidente em cada clima vale um voto. Empate entra no denominador. Em dezembro, 12 de 22 UFs tiveram taxa maior na chuva, 9 no sol e 1 empatou.

| Previsão e medida | Diferença observada | IC de 95% | p bilateral | Mínimo de decisão |
|---|---:|---:|---:|---:|
| H1 · A taxa de acidentes com vítimas na chuva não supera a do sol | −0,92 p.p. | −4,97 a +3,23 | 0,6780 | 2 p.p. |
| H2 · Mais mortos por acidente na chuva | +0,0269 | −0,0050 a +0,0584 | 0,1425 | 0,01 |
| H2 · Mais feridos por acidente na chuva | +0,0978 | −0,0247 a +0,2190 | 0,1538 | 0,05 |
| H3 · A parcela de UFs com taxa maior na chuva não ultrapassa 50% | +4,55 p.p. | −15,34 a +23,08 | 0,8318 | 10 p.p. |

**Nas três hipóteses, os dados não decidem.** Os quatro intervalos incluem zero. Isso não demonstra igualdade. Em H3, por exemplo, a direção observada é contrária à previsão, mas a incerteza é grande.

Os mínimos são escolhas de planejamento do projeto, declaradas antes do cálculo em `COMPARACOES`. Representam duas ocorrências com vítimas, uma morte ou cinco feridos a cada 100 acidentes, e 10 p.p. de distância da maioria simples entre UFs. A regra adotada exige p < 0,05 e o intervalo inteiro a pelo menos essa distância de zero. No sentido previsto, a hipótese fica **confirmada**. No sentido oposto, fica **não confirmada**. Nos demais casos, **os dados não decidem**. H2 exige confirmação dos dois desfechos. Uma contradição conclusiva em qualquer deles derruba a previsão conjunta.

H1 e H2 usam 20.000 reamostragens com reposição por clima para o intervalo percentil e 20.000 permutações dos rótulos para o teste, com semente `20251201`. H3 usa intervalo de Wilson e teste binomial exato contra 50%. A inferência supõe ocorrências independentes para H1 e H2 e UFs independentes para H3. A contagem por UF pode ser sensível a poucos registros. Os intervalos descrevem a incerteza sob essas hipóteses e não cobrem erros de classificação, exposição ao tráfego ou o efeito da quarentena.

### Catálogo de métricas

[`src/catalogo.py`](src/catalogo.py) associa cada métrica à sua fato, fórmula, unidade e filtro. O filtro padrão `TRUE` inclui todos os registros aprovados. A visão `acidentes` conserva uma linha por ocorrência para comparações por UF. A visão `clima_mes` usa uma linha por ano, mês e condição. A taxa é a soma dos acidentes com vítimas dividida pela soma dos acidentes. A conferência recalcula as 21 métricas em pandas a partir da trusted e interrompe a execução se houver divergência.

Para a gestão, o projeto propõe acompanhar **acidentes com vítimas** e **mortos** como KPIs de redução de danos. Os demais indicadores contextualizam volume, gravidade e distribuição. As variações `_mom` usam o mês civil imediatamente anterior. Contagens variam em % e taxas em pontos percentuais. Janeiro fica sem comparação.

Uma célula Python do Quarto pode consultar o catálogo a partir da raiz com o ambiente do projeto.

```python
from catalogo import CARTOES, consulta

mensal = consulta(CARTOES + [f"{k}_mom" for k in CARTOES], ["ano", "mes"])
dezembro = mensal.query("ano == 2025 and mes == 12")
por_clima = consulta(
    ["acidentes", "com_vitimas", "taxa_vitimas", "media_mortos", "media_feridos"],
    ["clima"], "ano = 2025 AND mes = 12 AND grupo IN ('chuva', 'sol')",
)
```

### Painel local

[`src/painel.py`](src/painel.py) consulta o catálogo e grava os agregados em `painel/visoes.js`. Mantenha os quatro arquivos da pasta `painel/` juntos. Abra `painel.html` com um duplo clique. Funciona offline e dispensa servidor. Selecione um mês ou clique no gráfico e use **Baixar CSV** para salvar os dados do mês da aba ativa.

| Aba | O que consultar |
|---|---|
| Visão geral | Cinco cartões nacionais, comparação com o mês anterior, evolução mensal e cinco UFs com mais acidentes com vítimas em todas as condições. |
| Chuva e sol | Volume e proporção de acidentes com vítimas em cada clima. |
| Gravidade | Mortos e feridos por acidente, incluindo as ocorrências sem vítimas no denominador. |
| Por UF | Tabela ordenável com totais, tamanhos dos grupos, taxas e diferença em p.p. O filtro regional afeta a tabela e o CSV. O resumo continua nacional. |

### Relatório para a coordenação operacional da PRF

O [arquivo Quarto](analises/relatorio.qmd) gera o PDF A4, a versão HTML autônoma e uma [cópia editável em DOCX](analises/relatorio.docx). Mantenha as alterações no arquivo `.qmd` para preservá-las na próxima renderização. As métricas vêm de `src/catalogo.py`, e os intervalos, p-valores e vereditos vêm de `analises/resultados.json`. O relatório compara os cartões de `painel/visoes.js` com o catálogo mês a mês e confere os achados dos títulos antes de renderizar. Se os dados mudarem, reexecute os quatro comandos da Etapa 3 e revise qualquer conclusão que falhar nessa conferência.

### Apresentação da Etapa 3

Os [slides em PDF](docs/apresentacao/Apresentacao_Etapa_3.pdf) e o [PowerPoint com notas de fala](docs/apresentacao/Apresentacao_Etapa_3.pptx) seguem o [roteiro de 15 minutos](docs/apresentacao/roteiro.md). Felipe apresenta os slides 1 a 4, Guilherme os slides 5 a 8 e Pedro os slides 9 a 12. No slide 10, abra o [painel local](painel/painel.html) para responder à pergunta do professor.

## 🏗️ Arquitetura

```text
Portal de Dados Abertos da PRF
        │  link fixo do Drive (só 2025, ano já encerrado) → ZIP
        ▼
📂 data/raw/            ← Bronze: CSV original, Latin-1, separador ; + metadado .meta.json
        │  src/ingest.py
        ▼
📂 data/trusted/        ← Silver: contrato Pandera, Parquet
📂 data/quarentena/     ← extremos e linhas que quebram o contrato
        │  src/transform.py
        ▼
analises/diagnostico.qmd   ← diagnóstico do dado bruto (Quarto)
analises/exploracao.qmd    ← exploração de janeiro a novembro; dezembro fica guardado
        │
        ▼
src/model.py            ← estrela, conferida contra a trusted
📂 data/gold/           ← dimensões, fato e fato agregada
        ├── src/catalogo.py  ← métricas conferidas contra a trusted
        └── src/painel.py    ← usa o catálogo e grava painel/visoes.js
📂 data/trusted/        → src/analise.py → analises/resultados.json (dezembro)
```

Não há API com chave. O projeto baixa só 2025, ano já encerrado. O ZIP de acidentes agrupados por ocorrência está num link fixo do Google Drive (`1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR`); o código não descobre o href na página, porque não precisa buscar ano novo.

## 📁 Estrutura de diretórios

```text
Projeto-Ci-ncia-de-Dados/
├── src/
│   ├── ingest.py            # Coleta: portal → ZIP → CSV, idempotente por id
│   ├── transform.py         # Saneamento, contrato Pandera, trusted e quarentena
│   ├── model.py             # Estrela: dimensões, fato, agregada e conferência
│   ├── analise.py           # Teste das três previsões na parte guardada
│   ├── catalogo.py          # Definições, consultas e conferência das métricas
│   ├── painel.py            # Geração das quatro visões do painel
│   └── projeto_prf/         # Pacote declarado no pyproject (ainda sem entrada)
├── analises/
│   ├── diagnostico.qmd      # Diagnóstico do dado bruto (Quarto)
│   ├── exploracao.qmd       # Exploração com dezembro de 2025 guardado
│   ├── resultados.json      # Estimativas, intervalos, p-valores e vereditos
│   ├── relatorio.qmd        # Relatório da Etapa 3 para a gestão
│   ├── relatorio.pdf        # Documento A4 para entrega
│   ├── modelo-relatorio.docx # Estilos usados pelo Quarto na saída DOCX
│   ├── relatorio.docx       # Cópia editável gerada pelo Quarto
│   └── relatorio.html       # Versão para o navegador
├── painel/                  # painel.html, estilo.css, painel.js e visoes.js
├── tests/test_etapa3.py     # Testes unitários e de integração
├── docs/
│   ├── apresentacao/        # Slides da Etapa 3 em PDF e PPTX e roteiro de fala
│   └── relatorio.qmd        # Relatório da Etapa 2, com os pontos do retorno
├── data/
│   ├── raw/                 # Bronze — datatran2025.csv e o .meta.json (não versionado)
│   ├── trusted/             # Silver — acidentes_prf2025.parquet (não versionado)
│   ├── quarentena/          # Rejeitados — rejeitados_prf2025.parquet (não versionado)
│   └── gold/                # Estrela — um parquet por tabela (não versionado)
├── _quarto.yml              # execute-dir: project
├── pyproject.toml           # Dependências gerenciadas pelo uv (Python ≥ 3.12)
├── uv.lock
├── .python-version
├── .gitignore               # Ignora .env, data/raw/, CSV, ZIP, Parquet, venv e cache
├── .env.example             # A fonte não exige chave; não há variável obrigatória
├── LICENSE
└── README.md
```

## 🔧 Parâmetros de coleta

Há um `.env.example` só para registrar que a fonte não exige chave. O código não lê segredo. Ano, link e chave de idempotência estão no código.

| Parâmetro | Onde | Padrão | Descrição |
|---|---|---|---|
| `ID_DRIVE_2025` | `src/ingest.py` | `1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR` | Arquivo fixo de acidentes 2025, agrupados por ocorrência |
| `ANO` | `src/ingest.py` | `2025` | Único ano baixado; já encerrado, sem varredura da página |
| `CHAVE_IDEMOTENCIA` | `src/ingest.py` | `id` | Coluna que impede gravar de novo a mesma ocorrência |
| `TRUSTED` | `src/transform.py` | `data/trusted/acidentes_prf2025.parquet` | Saída da camada confiável |
| `QUARENTENA` | `src/transform.py` | `data/quarentena/rejeitados_prf2025.parquet` | Saída dos rejeitados |
| `GOLD` | `src/model.py` | `data/gold/` | Um Parquet por tabela da estrela |

Portal: <https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf>

## 📐 O que cada etapa faz

### Coleta — `src/ingest.py`

- Baixa o ZIP de 2025 por um link fixo do Google Drive e extrai para um diretório temporário. Não lê o HTML do portal.
- Falha de download não cai num erro único: 403 sobe como `AcessoNegado`, 429 como `LimiteDeTaxa`, e timeout, falha de conexão, DNS ou HTTP 5xx como `FonteForaDoAr`.
- Primeira carga: move o CSV para `data/raw/` e grava `datatran2025.meta.json` com a data da coleta e a fonte. Se o metadado já existe, a data não é reescrita.
- Cargas seguintes: anexa só `id`s inéditos, sem reescrever o que já está no arquivo.
- CSV de origem em Latin-1, com separador `;` — formato publicado pela PRF. O arquivo de 2025 se chama `datatran2025.csv`.

### Qualidade — `src/transform.py`

- Lê o CSV de `data/raw/`, remove cópias exatas e fica com sete colunas. `data_inversa` entra junto do recorte da Etapa 1.
- Normaliza texto: UF em maiúsculas; condição meteorológica e classificação em minúsculas, sem espaço nas pontas.
- `mortos` e `feridos` nulos viram `0` e o tipo passa a `int8`.
- A classificação ausente, `none`, `null` ou string vazia vira `com vítimas fatais`. No arquivo de 2025 o único caso é o token `NA` (o pandas lê como nulo), id 652519, com 1 morto e 1 ferido.
- Ocorrências com condição `neve` ou `granizo` saem da base. Em 2025 isso removeu 1 registro de neve; granizo não apareceu.
- Acidentes com mais de 6 mortos ou mais de 13 feridos vão para quarentena, com motivo `acidente_extremo_isolado` e o instante da detecção. O 6 de mortos tem 3 ocorrências e fica na base. Parar feridos em 13 é uma escolha: 13 aparece 6 vezes e 15 aparece 7.
- Contrato Pandera bloqueante (`strict=True`): tipo, não nulo, `id` único, mortos e feridos ≥ 0, e a regra de duas colunas `sem vítimas` implica mortos = 0 e feridos = 0. No CSV de 2025 as 11.138 linhas sem vítimas cumprem a regra, sem exceção. Linha que falha no contrato também vai para a quarentena, com o nome da checagem. Erro de estrutura (coluna ausente, por exemplo) interrompe sem gravar.

### Leitura — `analises/`, `src/model.py` e `src/analise.py`

- `analises/diagnostico.qmd` percorre o diagnóstico do dado bruto: perfil (`SUMMARIZE`), duplicatas pela chave `id`, ausência, tratamento, quarentena e um mascaramento didático em `feridos`.
- `analises/exploracao.qmd` guarda dezembro de 2025 e consulta o resto por três views (`acidentes`, `base`, `vitimas`). As perguntas, a varredura e a tabela de hipóteses estão nesse arquivo. Dezembro não é usado para escrever a hipótese.
- `src/model.py` lê a trusted, monta a estrela, confere chave e medida e só então grava `data/gold/`. Se uma chave da fato não está na dimensão, ou se falta um dia no calendário, o script para e não grava.
- `src/analise.py` testa as previsões com a trusted de dezembro. O catálogo e o painel usam a gold para descrever todos os meses.

### Gold — `src/model.py`

O grão da fato é uma ocorrência. A data da fato é a própria `data_inversa`. UF, clima e classificação usam chave substituta. A fato agregada responde à comparação chuva × sol por mês: perde o `id` da ocorrência e guarda ano, mês e clima.

| Arquivo | Grão |
|---|---|
| `data/gold/dim_data.parquet` | um dia do período, inclusive dia sem acidente |
| `data/gold/dim_uf.parquet` | uma UF, com a região |
| `data/gold/dim_clima.parquet` | uma condição meteorológica, com grupo chuva, sol ou outro |
| `data/gold/dim_classificacao.parquet` | uma classificação, com o indicador de vítimas |
| `data/gold/fato_acidente.parquet` | um acidente, com mortos e feridos |
| `data/gold/fato_clima_mes.parquet` | um mês e uma condição, com contagens e somas |

Na carga de 2025, com a trusted de 72.479 linhas, o `model.py` gravou 365 dias, 27 UFs, 8 condições, 3 classificações, 72.479 fatos e 96 linhas na fato mês × clima (12 meses × 8 condições). A conferência fecha: 61.341 acidentes com vítimas, 5.957 mortos e 82.447 feridos dos dois lados.

Na fato agregada a conferência não compara a quantidade de linhas do grão com a fato. Compara a soma de `qtd_acidentes`, de `qtd_com_vitimas`, de `mortos` e de `feridos`. Não há taxa gravada nessa tabela: taxa é razão, e somar taxa conta o mesmo acidente duas vezes se alguém agregar de novo.

## 📊 Dicionário de dados (camada trusted)

O CSV bruto tem 30 colunas (identificação, data e hora, BR, km, município, causa, tipo, fase do dia, pista, pessoas, veículos, coordenadas, regional, delegacia, UOP). A camada trusted guarda sete. A data entra porque o gold precisa do calendário e a exploração corta dezembro. Sem ela na trusted, a estrela teria de reler o CSV.

| Campo | Tipo | Nullable | Descrição |
|---|---|---|---|
| `id` | int | Não | Identificador único da ocorrência. Chave de idempotência na coleta. |
| `data_inversa` | datetime | Não | Dia do acidente, como a PRF publica (AAAA-MM-DD). Dia inválido não passa no contrato. |
| `uf` | string | Não | Sigla da UF, em maiúsculas. |
| `condicao_metereologica` | string | Não | Tempo no momento do acidente, em minúsculas. A pesquisa compara `chuva` com `sol`. `neve` e `granizo` não entram na base. |
| `classificacao_acidente` | string | Não | `sem vítimas`, `com vítimas feridas` ou `com vítimas fatais`. Com vítimas = as duas últimas. Contrato: `sem vítimas` implica mortos = 0 e feridos = 0. |
| `mortos` | int8 | Não | Mortos na ocorrência. Nulo vira 0. Contrato: ≥ 0. Acima de 6, a linha vai para quarentena. |
| `feridos` | int8 | Não | Feridos já publicados pela PRF (não é soma calculada aqui). Nulo vira 0. Contrato: ≥ 0. Acima de 13, a linha vai para quarentena. |

A quarentena repete essas colunas e acrescenta `motivo` e `detectado_em`.

Na base bruta de 2025, antes do recorte: 56.181 com vítimas feridas, 11.138 sem vítimas, 5.209 com vítimas fatais e 1 sem classificação.

## 🧠 Decisões

**Por que anexar por `id` em vez de baixar de novo por cima?** A ocorrência já gravada não é reescrita. Rodar a coleta duas vezes não duplica linha e não altera o histórico byte a byte. O custo é explícito: correção da PRF com o mesmo `id` não substitui a versão local.

**Por que um link fixo, e não descobrir o href na página?** O projeto baixa só 2025, ano já encerrado. O ZIP de acidentes agrupados por ocorrência está num link fixo do Google Drive (`1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR`); o código não descobre o href na página, porque não precisa buscar ano novo. Não há chave de API.

**Por que Latin-1 e `;`?** É o formato do DATATRAN. Ler como UTF-8 ou com vírgula quebra acento e coluna.

**Por que `int8` em mortos e feridos?** No arquivo, o maior valor nem chega à casa das centenas (16 mortos e 49 feridos em 2025, e esses extremos saem para quarentena). `int8` basta e alivia a coluna.

**Por que quarentena em vez de apagar o outlier?** Acidente com muitos mortos é raro e ainda é um acidente. Entram na base os acidentes com até 6 mortos e até 13 feridos. Vai para a quarentena quem tem mortos maior que 6 ou feridos maior que 13. O 6 de mortos tem 3 ocorrências e fica na base: o corte é nesse valor, e não numa regra de menos de 5 recorrências. Para feridos, parar em 13 é uma escolha. O dado não impõe esse ponto: 13 aparece 6 vezes, e 15 aparece 7.

**Por que tirar `neve` e `granizo`?** São condições quase ausentes nessa base (uma ocorrência de neve em 2025). Entram como categoria que não sustenta comparação. Essas linhas não vão para a quarentena: saem antes.

**Por que imputar a classificação nula como fatal?** Havia uma linha sem classificação, com 1 morto e 1 ferido. A regra usa o que a própria ocorrência já registra, em vez de uma moda da coluna.

**Por que Pandera em vez de `assert` solto?** O contrato é código, versionado com o projeto. Falha de linha vai para a quarentena com o nome da checagem. Falha de estrutura aborta e não grava Parquet pela metade.

**Por que guardar a data na trusted?** O gold sai da trusted, não do CSV. A dimensão de data precisa de cada dia do período, e a exploração separa dezembro antes de olhar chuva contra sol. A coluna já vinha no DATATRAN. Ela não entra na comparação da Etapa 1, mas sem ela a Etapa 2 ou relê a fonte ou fica sem calendário.

**Por que `céu claro` não entra no grupo do sol?** A pergunta da Etapa 1 compara `chuva` com `sol`, os rótulos publicados. `céu claro` é o rótulo mais frequente, mas em janeiro a novembro ele não se comporta como `sol`: a taxa de vítimas é 84,55% contra 88,03%, a média de mortos é 0,0838 contra 0,0698, e no CSV bruto 14.581 dessas ocorrências estão em plena noite. `sol` tem 8. Juntar os dois mudaria as três comparações que dezembro vai testar. Na `dim_clima`, `céu claro` fica no grupo `outro`.

**Por que Parquet na trusted e CSV na raw?** O bruto fica no formato em que a PRF publicou, para a coleta continuar idempotente em cima do mesmo arquivo. A trusted é colunar, com tipo preservado (`int8` não volta a virar texto) e compressão. O diagnóstico em Quarto continua lendo o CSV, porque a pergunta dele é sobre o dado bruto.

**Por que DuckDB para o perfil e o catálogo?** A base de um ano cabe num laptop. O diagnóstico usa `SUMMARIZE` sobre o CSV e o catálogo consulta diretamente os Parquet da gold.

## 📚 Referências

- Dados abertos da PRF: <https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf>
- DuckDB: <https://duckdb.org/docs>
- Pandera: <https://pandera.readthedocs.io>
- Reis & Housley, *Fundamentals of Data Engineering*, O'Reilly, 2022 — camadas raw e trusted, e a ideia de que dado publicado ainda precisa de contrato para ser reutilizado.

## 📄 Licença

O repositório tem um arquivo `LICENSE`, ainda sem texto de licença.

Os microdados são da Polícia Rodoviária Federal. Quando houver licença neste repositório, ela cobre o código, não a base.

## 🎓 Sobre o projeto

Desenvolvido na disciplina Introdução à Ciência de Dados.

Autores: Felipe Silva, Guilherme José e Pedro Julius.

Dado aberto não é dado pronto. É dado que ainda precisa de contrato, de uma quarentena com motivo, e de uma pergunta que alguém consiga rodar de novo.
