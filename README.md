# 🛣️ Acidentes nas Rodovias Federais · Pipeline de Dados Abertos da PRF

O acidente está publicado — a pergunta é se a chuva concentra mais vítimas do que o sol.

Pipeline de dados para os acidentes registrados pela Polícia Rodoviária Federal nas rodovias federais (base DATATRAN). A finalidade da pesquisa é saber se existem mais acidentes com vítimas em clima chuvoso do que em clima com sol. Construído na disciplina Introdução à Ciência de Dados.

## 🎯 Contexto

A cada ano, a PRF registra dezenas de milhares de ocorrências nas BRs. A base é pública, no [portal de dados abertos da PRF](https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf), mas chega em ZIP hospedado no Google Drive: CSV em Latin-1, separado por `;`, com 30 colunas e sem contrato de qualidade.

A carga de **2025** tem **72.529** ocorrências, nas **27** UFs, de 1º de janeiro a 31 de dezembro. O pipeline não analisa as 30 colunas. Ele entrega um recorte com contrato, em Parquet, para uma comparação:

**Existem mais acidentes com vítimas quando o clima é chuvoso do que quando há sol?**

Na camada trusted, essa pergunta usa três rótulos já publicados pela PRF:

| Lado da comparação | Regra |
|---|---|
| Clima chuvoso | `condicao_metereologica = chuva` |
| Clima com sol | `condicao_metereologica = sol` |
| Acidente com vítimas | `classificacao_acidente` diferente de `sem vítimas` — entra `com vítimas feridas` e `com vítimas fatais` |

`céu claro`, `garoa/chuvisco`, `nublado`, `nevoeiro/neblina`, `vento` e `ignorado` ficam de fora dessa comparação: não são nem `chuva` nem `sol`.

O que o repositório entrega hoje é o caminho até essa tabela: coleta, saneamento e o diagnóstico de qualidade em `diagnostico.qmd`.

## ⚡ Reprodutibilidade

Os CSV, ZIP e Parquet **não vão para o Git** (veja `.gitignore`). Clonar o repositório não traz a base: a primeira execução baixa o arquivo no portal. Rode os comandos na raiz do projeto — os scripts gravam em `./data`.

```bash
git clone https://github.com/felipesmatos/Projeto-Ci-ncia-de-Dados.git
cd Projeto-Ci-ncia-de-Dados

uv sync

uv run python src/ingest.py       # coleta → data/raw/
uv run python src/transform.py    # saneamento → data/trusted/ e data/quarentena/
uv run python src/analise.py      # perfil rápido da classificação, via DuckDB
```

O diagnóstico da aula (perfil, duplicatas, ausência, tratamento e quarentena) está em Quarto. O Quarto não entra no `uv sync`; é uma ferramenta à parte:

```bash
quarto render diagnostico.qmd
```

**Reexecutar a coleta é seguro.** O `ingest` grava o CSV na primeira vez e, nas seguintes, só anexa ocorrências cujo `id` ainda não está no arquivo. Linhas já gravadas permanecem byte a byte. Se o portal republicar uma correção com o mesmo `id`, a versão antiga continua — a chave impede duplicata, e também impede atualizar a linha.

**Reexecutar o `transform` regrava** os Parquet de `data/trusted/` e `data/quarentena/`. Essa camada não é append-only.

Na carga de 2025 o `transform` produziu:

| Destino | Linhas | O que é |
|---|---:|---|
| `data/trusted/acidentes_prf2025.parquet` | 72.479 | Base que passou no contrato |
| `data/quarentena/rejeitados_prf2025.parquet` | 49 | Acidentes extremos (`mortos > 6` ou `feridos > 13`) |
| fora das duas | 1 | Ocorrência com condição `neve`, excluída antes da quarentena |

## 🏗️ Arquitetura

```text
Portal de Dados Abertos da PRF
        │  HTML → link do Drive → ZIP
        ▼
📂 data/raw/            ← Bronze: CSV original, Latin-1, separador ;
        │  src/ingest.py
        ▼
📂 data/trusted/        ← Silver: contrato Pandera, Parquet
📂 data/quarentena/     ← extremos e linhas que quebram o contrato
        │  src/transform.py
        ▼
src/analise.py          ← perfil em SQL (DuckDB)
diagnostico.qmd         ← diagnóstico do dado bruto (Quarto)
```

Não há API com chave. A coleta lê a tabela do portal, acha o ZIP do ano e da palavra-chave (`acidentes`) e baixa com `gdown`, porque o arquivo está no Google Drive.

## 📁 Estrutura de diretórios

```text
Projeto-Ci-ncia-de-Dados/
├── src/
│   ├── ingest.py            # Coleta: portal → ZIP → CSV, idempotente por id
│   ├── transform.py         # Saneamento, contrato Pandera, trusted e quarentena
│   ├── analise.py           # Perfil da classificação via DuckDB
│   └── projeto_prf/         # Pacote declarado no pyproject (ainda sem entrada)
├── diagnostico.qmd          # Diagnóstico do dado bruto (Quarto)
├── docs/
│   └── relatorio.qmd        # Reservado para o relatório
├── data/
│   ├── raw/                 # Bronze — datatran2025.csv (não versionado)
│   ├── trusted/             # Silver — acidentes_prf2025.parquet (não versionado)
│   └── quarentena/          # Rejeitados — rejeitados_prf2025.parquet (não versionado)
├── pyproject.toml           # Dependências gerenciadas pelo uv (Python ≥ 3.12)
├── uv.lock
├── .python-version
├── .gitignore               # Ignora CSV, ZIP, Parquet, venv e cache
├── LICENSE
└── README.md
```

## 🔧 Parâmetros de coleta

Não há `.env`. Ano, palavra-chave e chave de idempotência estão no código.

| Parâmetro | Onde | Padrão | Descrição |
|---|---|---|---|
| `anos_desejados` | `src/ingest.py` (`__main__`) | `[2025]` | Anos procurados na tabela do portal |
| `palavra_chave` | chamada de `baixar_dados_prf` | `acidentes` | Texto da linha do portal (também casa com "infrac") |
| `CHAVE_IDEMOTENCIA` | `src/ingest.py` | `id` | Coluna que impede gravar de novo a mesma ocorrência |
| `TRUSTED` | `src/transform.py` | `data/trusted/acidentes_prf2025.parquet` | Saída da camada confiável |
| `QUARENTENA` | `src/transform.py` | `data/quarentena/rejeitados_prf2025.parquet` | Saída dos rejeitados |

Portal: <https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf>

## 📐 O que cada etapa faz

### Coleta — `src/ingest.py`

- Lê a página de dados abertos e localiza a linha do ano (BeautifulSoup).
- Baixa o ZIP do Google Drive (`gdown`) e extrai para um diretório temporário.
- Primeira carga: move o CSV para `data/raw/`.
- Cargas seguintes: anexa só `id`s inéditos, sem reescrever o que já está no arquivo.
- CSV de origem em Latin-1, com separador `;` — formato publicado pela PRF. O arquivo de 2025 se chama `datatran2025.csv`.

### Qualidade — `src/transform.py`

- Lê o CSV de `data/raw/`, remove cópias exatas e fica com seis colunas.
- Normaliza texto: UF em maiúsculas; condição meteorológica e classificação em minúsculas, sem espaço nas pontas.
- `mortos` e `feridos` nulos viram `0` e o tipo passa a `int8`.
- A classificação ausente, `none`, `null` ou string vazia vira `com vítimas fatais`. No arquivo de 2025 havia um único nulo, numa ocorrência com 1 morto e 1 ferido.
- Ocorrências com condição `neve` ou `granizo` saem da base. Em 2025 isso removeu 1 registro de neve; granizo não apareceu.
- Acidentes com mais de 6 mortos ou mais de 13 feridos vão para quarentena, com motivo `acidente_extremo_isolado` e o instante da detecção.
- Contrato Pandera bloqueante (`strict=True`): tipo, não nulo, `id` único, mortos e feridos ≥ 0. Linha que falha no contrato também vai para a quarentena, com o nome da checagem. Erro de estrutura (coluna ausente, por exemplo) interrompe sem gravar.

### Leitura — `src/analise.py` e `diagnostico.qmd`

- `analise.py` abre o CSV bruto no DuckDB e conta os valores de `classificacao_acidente`. A linha que aponta para o Parquet trusted está no arquivo, comentada.
- `diagnostico.qmd` percorre o diagnóstico do dado bruto: perfil (`SUMMARIZE`), duplicatas pela chave `id`, ausência, tratamento, quarentena e um mascaramento didático em `feridos`.

## 📊 Dicionário de dados (camada trusted)

O CSV bruto tem 30 colunas (identificação, data e hora, BR, km, município, causa, tipo, fase do dia, pista, pessoas, veículos, coordenadas, regional, delegacia, UOP). A camada trusted guarda seis.

| Campo | Tipo | Nullable | Descrição |
|---|---|---|---|
| `id` | int | Não | Identificador único da ocorrência. Chave de idempotência na coleta. |
| `uf` | string | Não | Sigla da UF, em maiúsculas. |
| `condicao_metereologica` | string | Não | Tempo no momento do acidente, em minúsculas. A pesquisa compara `chuva` com `sol`. `neve` e `granizo` não entram na base. |
| `classificacao_acidente` | string | Não | `sem vítimas`, `com vítimas feridas` ou `com vítimas fatais`. Com vítimas = as duas últimas. |
| `mortos` | int8 | Não | Mortos na ocorrência. Nulo vira 0. Contrato: ≥ 0. Acima de 6, a linha vai para quarentena. |
| `feridos` | int8 | Não | Feridos já publicados pela PRF (não é soma calculada aqui). Nulo vira 0. Contrato: ≥ 0. Acima de 13, a linha vai para quarentena. |

A quarentena repete essas colunas e acrescenta `motivo` e `detectado_em`.

Na base bruta de 2025, antes do recorte: 56.181 com vítimas feridas, 11.138 sem vítimas, 5.209 com vítimas fatais e 1 sem classificação.

## 🧠 Decisões

**Por que anexar por `id` em vez de baixar de novo por cima?** A ocorrência já gravada não é reescrita. Rodar a coleta duas vezes não duplica linha e não altera o histórico byte a byte. O custo é explícito: correção da PRF com o mesmo `id` não substitui a versão local.

**Por que raspar o portal em vez de uma URL fixa?** A página lista os arquivos numa tabela, e o ZIP está no Google Drive. O `ingest` acha o link do ano e a biblioteca `gdown` faz o download. Não há chave de API.

**Por que Latin-1 e `;`?** É o formato do DATATRAN. Ler como UTF-8 ou com vírgula quebra acento e coluna.

**Por que `int8` em mortos e feridos?** No arquivo, o maior valor nem chega à casa das centenas (16 mortos e 49 feridos em 2025, e esses extremos saem para quarentena). `int8` basta e alivia a coluna.

**Por que quarentena em vez de apagar o outlier?** Acidente com muitos mortos é raro e ainda é um acidente. O corte (mais de 6 mortos ou mais de 13 feridos) tira o caso da base principal e o guarda, com motivo, para quem quiser olhar a cauda.

**Por que tirar `neve` e `granizo`?** São condições quase ausentes nessa base (uma ocorrência de neve em 2025). Entram como categoria que não sustenta comparação. Essas linhas não vão para a quarentena: saem antes.

**Por que imputar a classificação nula como fatal?** Havia uma linha sem classificação, com 1 morto e 1 ferido. A regra usa o que a própria ocorrência já registra, em vez de uma moda da coluna.

**Por que Pandera em vez de `assert` solto?** O contrato é código, versionado com o projeto. Falha de linha vai para a quarentena com o nome da checagem. Falha de estrutura aborta e não grava Parquet pela metade.

**Por que Parquet na trusted e CSV na raw?** O bruto fica no formato em que a PRF publicou, para a coleta continuar idempotente em cima do mesmo arquivo. A trusted é colunar, com tipo preservado (`int8` não volta a virar texto) e compressão. O diagnóstico em Quarto continua lendo o CSV, porque a pergunta dele é sobre o dado bruto.

**Por que DuckDB para o perfil?** A base de um ano cabe num laptop. `SUMMARIZE` e `GROUP BY` leem o CSV sem montar um cluster. `analise.py` sobe o arquivo no pandas e consulta por cima; o `diagnostico.qmd` aponta o DuckDB direto no caminho do CSV.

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
