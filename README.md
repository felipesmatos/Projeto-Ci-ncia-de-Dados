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

O que o repositório entrega é o caminho até essa comparação: coleta, saneamento, o diagnóstico em `analises/diagnostico.qmd`, a exploração em `analises/exploracao.qmd` e o gold em estrela, gravado por `src/model.py`.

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
```

O Quarto não entra no `uv sync`. `uv run quarto` chama o executável `quarto` do sistema, com o ambiente do projeto. O `_quarto.yml` da raiz fixa `execute-dir: project`, então os `.qmd` em `analises/` continuam lendo `data/...` a partir da raiz.

`src/analise.py` é um perfil opcional da classificação no CSV bruto. Não faz parte da sequência acima.

**Reexecutar a coleta é seguro.** O `ingest` grava o CSV na primeira vez e, nas seguintes, só anexa ocorrências cujo `id` ainda não está no arquivo. Linhas já gravadas permanecem byte a byte. Se o portal republicar uma correção com o mesmo `id`, a versão antiga continua — a chave impede duplicata, e também impede atualizar a linha.

**Reexecutar o `transform` regrava** os Parquet de `data/trusted/` e `data/quarentena/`. Essa camada não é append-only. **Reexecutar o `model.py` regrava** `data/gold/`. Apagar a pasta e rodar de novo produz as mesmas tabelas.

Na carga de 2025 o `transform` produziu:

| Destino | Linhas | O que é |
|---|---:|---|
| `data/trusted/acidentes_prf2025.parquet` | 72.479 | Base que passou no contrato |
| `data/quarentena/rejeitados_prf2025.parquet` | 49 | Acidentes extremos (`mortos > 6` ou `feridos > 13`) |
| fora das duas | 1 | Ocorrência com condição `neve`, excluída antes da quarentena |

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
```

Não há API com chave. O projeto baixa só 2025, ano já encerrado. O ZIP de acidentes agrupados por ocorrência está num link fixo do Google Drive (`1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR`); o código não descobre o href na página, porque não precisa buscar ano novo.

## 📁 Estrutura de diretórios

```text
Projeto-Ci-ncia-de-Dados/
├── src/
│   ├── ingest.py            # Coleta: portal → ZIP → CSV, idempotente por id
│   ├── transform.py         # Saneamento, contrato Pandera, trusted e quarentena
│   ├── model.py             # Estrela: dimensões, fato, agregada e conferência
│   ├── analise.py           # Perfil opcional da classificação via DuckDB
│   └── projeto_prf/         # Pacote declarado no pyproject (ainda sem entrada)
├── analises/
│   ├── diagnostico.qmd      # Diagnóstico do dado bruto (Quarto)
│   └── exploracao.qmd       # Exploração com dezembro de 2025 guardado
├── docs/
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
- `analise.py` abre o CSV bruto no DuckDB e conta os valores de `classificacao_acidente`. A linha que aponta para o Parquet trusted está no arquivo, comentada. É opcional.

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

**Por que DuckDB para o perfil?** A base de um ano cabe num laptop. `SUMMARIZE` e `GROUP BY` leem o CSV sem montar um cluster. `analise.py` sobe o arquivo no pandas e consulta por cima; o `analises/diagnostico.qmd` aponta o DuckDB direto no caminho do CSV.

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
