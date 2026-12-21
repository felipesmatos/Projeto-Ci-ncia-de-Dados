"""Gold da PRF: estrela gravada a partir da trusted.

A fato_acidente tem uma linha por ocorrência. dim_data usa a própria data
e cobre todo dia do período, inclusive os sem acidente. As outras dimensões
levam chave substituta. fato_clima_mes agrega mortos, feridos e a contagem
de acidentes com vítimas por mês e condição meteorológica.

A conferência de chaves roda antes de gravar. Chave da fato sem par na
dimensão, ou dia faltando no calendário, encerra o script e não escreve
data/gold/.
"""

import shutil
import tempfile
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ARQUIVOS_TRUSTED = {
    "acidentes": Path("./data/trusted/acidentes_prf2025.parquet"),
}
TABELAS_TRUSTED = list(ARQUIVOS_TRUSTED)
TABELAS_GOLD = [
    "dim_data",
    "dim_uf",
    "dim_clima",
    "dim_classificacao",
    "fato_acidente",
    "fato_clima_mes",
]
# Coluna da fato -> tabela da dimensão. A coluna tem o mesmo nome dos dois lados.
CHAVES = {
    "fato_acidente": {
        "data": "dim_data",
        "uf_sk": "dim_uf",
        "clima_sk": "dim_clima",
        "classificacao_sk": "dim_classificacao",
    },
    "fato_clima_mes": {
        "clima_sk": "dim_clima",
    },
}
CONFERENCIA = [
    {
        "gold": "fato_acidente",
        "origem": "trusted",
        "medidas": ["mortos", "feridos"],
    },
    {
        "gold": "fato_clima_mes",
        "origem": "fato_acidente",
        "medidas": ["mortos", "feridos"],
    },
]

GOLD = Path("./data/gold")

# generate_series inclui o último dia. range() do DuckDB para um dia antes:
# a checagem abaixo aponta essa data e não grava.
SQL_CALENDARIO = """
    SELECT CAST(d AS DATE) AS data
    FROM generate_series(DATE '{inicio}', DATE '{fim}', INTERVAL 1 DAY) AS t(d)
"""

REGIOES = {
    "AC": "Norte",
    "AM": "Norte",
    "AP": "Norte",
    "PA": "Norte",
    "RO": "Norte",
    "RR": "Norte",
    "TO": "Norte",
    "AL": "Nordeste",
    "BA": "Nordeste",
    "CE": "Nordeste",
    "MA": "Nordeste",
    "PB": "Nordeste",
    "PE": "Nordeste",
    "PI": "Nordeste",
    "RN": "Nordeste",
    "SE": "Nordeste",
    "DF": "Centro-Oeste",
    "GO": "Centro-Oeste",
    "MT": "Centro-Oeste",
    "MS": "Centro-Oeste",
    "ES": "Sudeste",
    "MG": "Sudeste",
    "RJ": "Sudeste",
    "SP": "Sudeste",
    "PR": "Sul",
    "RS": "Sul",
    "SC": "Sul",
}
MESES = [
    "janeiro",
    "fevereiro",
    "março",
    "abril",
    "maio",
    "junho",
    "julho",
    "agosto",
    "setembro",
    "outubro",
    "novembro",
    "dezembro",
]
DIAS = [
    "segunda-feira",
    "terça-feira",
    "quarta-feira",
    "quinta-feira",
    "sexta-feira",
    "sábado",
    "domingo",
]


def grupo_clima(condicao: str) -> str:
    # céu claro fica em "outro". Em janeiro a novembro ele não se comporta
    # como sol: a taxa de vítimas e a média de mortos divergem, e o CSV
    # bruto registra milhares dessas ocorrências em plena noite.
    if condicao == "chuva":
        return "chuva"
    if condicao == "sol":
        return "sol"
    return "outro"


def carregar() -> dict[str, pd.DataFrame]:
    tabelas = {}
    for nome in TABELAS_TRUSTED:
        caminho = ARQUIVOS_TRUSTED[nome]
        if not caminho.exists():
            raise SystemExit(f"trusted ausente: {caminho}. Rode src/transform.py.")
        df = pd.read_parquet(caminho)
        if "data_inversa" not in df.columns:
            raise SystemExit(
                "trusted sem data_inversa. Rode src/transform.py de novo."
            )
        df["data_inversa"] = pd.to_datetime(df["data_inversa"]).dt.normalize()
        tabelas[nome] = df
    return tabelas


def calendario(inicio: pd.Timestamp, fim: pd.Timestamp) -> pd.DataFrame:
    ini = pd.Timestamp(inicio).strftime("%Y-%m-%d")
    final = pd.Timestamp(fim).strftime("%Y-%m-%d")
    dias = duckdb.sql(SQL_CALENDARIO.format(inicio=ini, fim=final)).df()
    dias["data"] = pd.to_datetime(dias["data"]).dt.normalize()
    dias["ano"] = dias["data"].dt.year.astype("int16")
    dias["mes"] = dias["data"].dt.month.astype("int8")
    dias["trimestre"] = dias["data"].dt.quarter.astype("int8")
    dias["nome_mes"] = dias["mes"].map(lambda mes: MESES[int(mes) - 1])
    dias["dia_semana"] = dias["data"].dt.dayofweek.map(lambda dia: DIAS[int(dia)])
    return dias.sort_values("data").reset_index(drop=True)


def dimensoes(trusted: pd.DataFrame) -> dict[str, pd.DataFrame]:
    dim_data = calendario(trusted["data_inversa"].min(), trusted["data_inversa"].max())

    dim_uf = (
        trusted[["uf"]].drop_duplicates().sort_values("uf").reset_index(drop=True)
    )
    sem_regiao = sorted(set(dim_uf["uf"]) - set(REGIOES))
    if sem_regiao:
        raise SystemExit(
            "UF sem região, nada foi gravado: " + ", ".join(sem_regiao)
        )
    dim_uf.insert(0, "uf_sk", (dim_uf.index + 1).astype("int32"))
    dim_uf["regiao"] = dim_uf["uf"].map(REGIOES)

    dim_clima = (
        trusted[["condicao_metereologica"]]
        .drop_duplicates()
        .sort_values("condicao_metereologica")
        .reset_index(drop=True)
    )
    dim_clima.insert(0, "clima_sk", (dim_clima.index + 1).astype("int32"))
    dim_clima["grupo"] = dim_clima["condicao_metereologica"].map(grupo_clima)

    dim_classe = (
        trusted[["classificacao_acidente"]]
        .drop_duplicates()
        .sort_values("classificacao_acidente")
        .reset_index(drop=True)
    )
    dim_classe.insert(0, "classificacao_sk", (dim_classe.index + 1).astype("int32"))
    dim_classe["com_vitimas"] = (
        dim_classe["classificacao_acidente"].ne("sem vítimas").astype("int8")
    )
    return {
        "dim_data": dim_data,
        "dim_uf": dim_uf,
        "dim_clima": dim_clima,
        "dim_classificacao": dim_classe,
    }


def fatos(trusted: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    base = (
        trusted.merge(dims["dim_uf"][["uf_sk", "uf"]], on="uf", how="left")
        .merge(
            dims["dim_clima"][["clima_sk", "condicao_metereologica"]],
            on="condicao_metereologica",
            how="left",
        )
        .merge(
            dims["dim_classificacao"][["classificacao_sk", "classificacao_acidente"]],
            on="classificacao_acidente",
            how="left",
        )
    )
    fato = base.rename(columns={"data_inversa": "data"})[
        ["id", "data", "uf_sk", "clima_sk", "classificacao_sk", "mortos", "feridos"]
    ].copy()
    fato["id"] = fato["id"].astype("int64")
    fato["data"] = pd.to_datetime(fato["data"]).dt.normalize()
    fato["mortos"] = fato["mortos"].astype("int64")
    fato["feridos"] = fato["feridos"].astype("int64")
    fato = fato.sort_values(["id", "data"]).reset_index(drop=True)
    if fato["id"].duplicated().any():
        raise SystemExit("fato_acidente com id duplicado, nada foi gravado")
    return {"fato_acidente": fato}


def agregada(
    fats: dict[str, pd.DataFrame], dims: dict[str, pd.DataFrame]
) -> dict[str, pd.DataFrame]:
    fato = fats["fato_acidente"].merge(
        dims["dim_classificacao"][["classificacao_sk", "com_vitimas"]],
        on="classificacao_sk",
        how="left",
    )
    fato["ano"] = fato["data"].dt.year.astype("int16")
    fato["mes"] = fato["data"].dt.month.astype("int8")
    fato["com_vitimas"] = fato["com_vitimas"].astype("int64")
    agrupada = (
        fato.groupby(["ano", "mes", "clima_sk"], as_index=False)
        .agg(
            qtd_acidentes=("id", "count"),
            qtd_com_vitimas=("com_vitimas", "sum"),
            mortos=("mortos", "sum"),
            feridos=("feridos", "sum"),
        )
        .sort_values(["ano", "mes", "clima_sk"])
        .reset_index(drop=True)
    )
    for coluna in ("qtd_acidentes", "qtd_com_vitimas", "mortos", "feridos"):
        agrupada[coluna] = agrupada[coluna].astype("int64")
    agrupada["clima_sk"] = agrupada["clima_sk"].astype("int32")
    return {"fato_clima_mes": agrupada}


def exigir_calendario(
    dim_data: pd.DataFrame, inicio: pd.Timestamp, fim: pd.Timestamp
) -> None:
    esperado = pd.date_range(pd.Timestamp(inicio), pd.Timestamp(fim), freq="D")
    temos = pd.to_datetime(dim_data["data"]).dt.normalize()
    faltam = esperado.difference(temos)
    if len(faltam):
        amostra = ", ".join(dia.date().isoformat() for dia in list(faltam)[:8])
        raise SystemExit(
            f"chave ausente em dim_data, nada foi gravado: {amostra}"
        )


def exigir_chaves(tabelas: dict[str, pd.DataFrame]) -> None:
    faltas = []
    for fato, mapa in CHAVES.items():
        for coluna, dimensao in mapa.items():
            serie = tabelas[fato][coluna]
            if serie.isna().any():
                faltas.append(f"{fato}.{coluna} tem nulo e não acha {dimensao}")
                continue
            conhecidas = set(tabelas[dimensao][coluna].dropna().unique())
            ausentes = set(serie.unique()) - conhecidas
            if ausentes:
                amostra = ", ".join(str(valor) for valor in sorted(ausentes)[:8])
                faltas.append(
                    f"{fato}.{coluna} ausente em {dimensao}: {amostra}"
                )
    if faltas:
        raise SystemExit(
            "chave ausente na dimensão, nada foi gravado:\n" + "\n".join(faltas)
        )


def _soma(df: pd.DataFrame, coluna: str) -> int:
    return int(df[coluna].astype("int64").sum())


def _vitimas_da_fato(fato: pd.DataFrame, tabelas: dict[str, pd.DataFrame]) -> int:
    classe = tabelas["dim_classificacao"][["classificacao_sk", "com_vitimas"]]
    junto = fato.merge(classe, on="classificacao_sk", how="left")
    return int(junto["com_vitimas"].astype("int64").sum())


def montar_conferencia(
    trusted: pd.DataFrame, tabelas: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    origens = {"trusted": trusted, **tabelas}
    linhas = []
    for item in CONFERENCIA:
        origem = origens[item["origem"]]
        gold = tabelas[item["gold"]]
        if item["gold"] == "fato_clima_mes":
            contagem_gold = _soma(gold, "qtd_acidentes")
            vitimas_origem = _vitimas_da_fato(origem, tabelas)
            vitimas_gold = _soma(gold, "qtd_com_vitimas")
        else:
            contagem_gold = len(gold)
            vitimas_origem = int(
                origem["classificacao_acidente"].ne("sem vítimas").sum()
            )
            vitimas_gold = _vitimas_da_fato(gold, tabelas)
        registro = {
            "comparacao": f"{item['gold']} x {item['origem']}",
            "contagem_origem": len(origem),
            "contagem_gold": contagem_gold,
            "com_vitimas_origem": vitimas_origem,
            "com_vitimas_gold": vitimas_gold,
        }
        for medida in item["medidas"]:
            registro[f"{medida}_origem"] = _soma(origem, medida)
            registro[f"{medida}_gold"] = _soma(gold, medida)
        linhas.append(registro)
    return pd.DataFrame(linhas)


def exigir_conferencia(quadro: pd.DataFrame) -> None:
    falhas = []
    for _, linha in quadro.iterrows():
        pares = [nome[: -len("_origem")] for nome in linha.index if nome.endswith("_origem")]
        for par in pares:
            if int(linha[f"{par}_origem"]) != int(linha[f"{par}_gold"]):
                falhas.append(
                    f"{linha['comparacao']}: {par} "
                    f"{linha[f'{par}_origem']} != {linha[f'{par}_gold']}"
                )
    if falhas:
        raise SystemExit(
            "conferência falhou, nada foi gravado:\n"
            + quadro.to_string(index=False)
            + "\n"
            + "\n".join(falhas)
        )


def gravar(tabelas: dict[str, pd.DataFrame]) -> None:
    extras = sorted(set(tabelas) - set(TABELAS_GOLD))
    ausentes = [nome for nome in TABELAS_GOLD if nome not in tabelas]
    if extras or ausentes:
        raise SystemExit(
            "TABELAS_GOLD não bate com o que foi montado, nada foi gravado: "
            f"ausentes={ausentes} extras={extras}"
        )

    with tempfile.TemporaryDirectory() as tmp:
        pasta = Path(tmp)
        for nome in TABELAS_GOLD:
            tabela = pa.Table.from_pandas(tabelas[nome], preserve_index=False)
            pq.write_table(
                tabela.replace_schema_metadata(None),
                pasta / f"{nome}.parquet",
                compression="snappy",
            )
        if GOLD.exists():
            shutil.rmtree(GOLD)
        shutil.copytree(pasta, GOLD)

    for nome in TABELAS_GOLD:
        print(f"{nome}: {len(tabelas[nome]):6d} linhas  ->  {(GOLD / (nome + '.parquet')).as_posix()}")


def main() -> None:
    carregadas = carregar()
    trusted = carregadas["acidentes"]
    dims = dimensoes(trusted)
    fats = fatos(trusted, dims)
    agr = agregada(fats, dims)
    tabelas = {**dims, **fats, **agr}

    exigir_calendario(
        tabelas["dim_data"],
        trusted["data_inversa"].min(),
        trusted["data_inversa"].max(),
    )
    exigir_chaves(tabelas)
    quadro = montar_conferencia(trusted, tabelas)
    exigir_conferencia(quadro)
    gravar(tabelas)

    print()
    print("conferência (origem e gold lado a lado)")
    print(
        "na fato_clima_mes, contagem_gold é a soma de qtd_acidentes, "
        "não a quantidade de linhas do grão mês x clima"
    )
    print(quadro.to_string(index=False))


if __name__ == "__main__":
    main()
