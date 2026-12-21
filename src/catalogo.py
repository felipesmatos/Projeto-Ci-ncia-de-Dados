"""Métricas da PRF. Uso em scripts e no Quarto: from catalogo import CATALOGO, consulta."""

import re
from functools import cache
from pathlib import Path

import duckdb
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
DIR_GOLD = RAIZ / "data/gold"
TRUSTED = RAIZ / "data/trusted/acidentes_prf2025.parquet"

FATOS = {
    "acidentes": {
        "tabela": "fato_acidente",
        "granularidade": "uma ocorrência identificada por id",
        "dimensoes": ["data", "ano", "mes", "uf", "regiao", "clima", "grupo", "classificacao"],
    },
    "clima_mes": {
        "tabela": "fato_clima_mes",
        "granularidade": "um ano, mês e condição meteorológica",
        "dimensoes": ["ano", "mes", "clima", "grupo"],
    },
}


# O filtro TRUE abrange todos os registros aprovados. O recorte da consulta é adicional.
# Taxas em frações de 0 a 1. A agregada sempre divide somas, inclusive no total anual.
def metrica(rotulo, formula, unidade="inteiro", fato="clima_mes", objetivo=None):
    return {
        "rotulo": rotulo,
        "fato": fato,
        "formula": formula,
        "filtro": "TRUE",
        "unidade": unidade,
        "kpi": objetivo is not None,
        "objetivo": objetivo,
    }


METRICAS = {
    "acidentes": metrica("Acidentes", "SUM(qtd_acidentes)::BIGINT"),
    "com_vitimas": metrica(
        "Com vítimas",
        "SUM(qtd_com_vitimas)::BIGINT",
        objetivo="Reduzir o número de acidentes com vítimas.",
    ),
    "taxa_vitimas": metrica(
        "Taxa com vítimas", "SUM(qtd_com_vitimas) / NULLIF(SUM(qtd_acidentes), 0)", "%"
    ),
    "mortos": metrica(
        "Mortos",
        "SUM(mortos)::BIGINT",
        objetivo="Reduzir o número de mortes nas rodovias federais.",
    ),
    "feridos": metrica("Feridos", "SUM(feridos)::BIGINT"),
    "media_mortos": metrica(
        "Mortos por acidente", "SUM(mortos) / NULLIF(SUM(qtd_acidentes), 0)", "média"
    ),
    "media_feridos": metrica(
        "Feridos por acidente", "SUM(feridos) / NULLIF(SUM(qtd_acidentes), 0)", "média"
    ),
    "acidentes_uf": metrica("Acidentes por UF", "COUNT(*)", fato="acidentes"),
    "com_vitimas_uf": metrica("Com vítimas por UF", "SUM(com_vitimas)::BIGINT", fato="acidentes"),
    "taxa_vitimas_uf": metrica("Taxa por UF", "AVG(com_vitimas)", "%", fato="acidentes"),
}

# O excesso é medido por UF antes de contar quantas UFs estão em cada situação.
# Uma média sem observações é NULL. A UF continua na tabela, mas não entra no par.
taxa = METRICAS["taxa_vitimas_uf"]["formula"]
METRICAS["diferenca_pp"] = metrica(
    "Taxa na chuva menos taxa no sol",
    f"100 * ({taxa} FILTER (WHERE clima = 'chuva') - {taxa} FILTER (WHERE clima = 'sol'))",
    "p.p.",
    fato="acidentes",
)
CONTAGENS_UF = {
    "comparaveis": ("UFs comparáveis", "IS NOT NULL"),
    "chuva_maior": ("Taxa maior na chuva", "> 0"),
    "sol_maior": ("Taxa maior no sol", "< 0"),
    "empates": ("Taxas iguais", "= 0"),
    "sem_par": ("Sem os dois climas", "IS NULL"),
}
for nome, (rotulo, condicao) in CONTAGENS_UF.items():
    METRICAS[nome] = metrica(
        rotulo, f"COUNT(*) FILTER (WHERE diferenca_pp {condicao})", fato="acidentes"
    )

CARTOES = ["acidentes", "com_vitimas", "taxa_vitimas", "mortos", "feridos"]
for nome in CARTOES:
    pontos = METRICAS[nome]["unidade"] == "%"
    METRICAS[nome + "_mom"] = {
        "base": nome,
        "fato": METRICAS[nome]["fato"],
        "deslocamento_meses": 1,
        "comparacao": "p.p." if pontos else "%",
        "filtro": METRICAS[nome]["filtro"],
        "formula": "100 * (atual - anterior)"
        if pontos
        else "100 * (atual / NULLIF(anterior, 0) - 1)",
        "kpi": False,
    }

CATALOGO = {"fatos": FATOS, "metricas": METRICAS}


@cache
def conectar():
    con = duckdb.connect()
    for tabela in (
        "fato_acidente",
        "fato_clima_mes",
        "dim_data",
        "dim_clima",
        "dim_classificacao",
        "dim_uf",
    ):
        arquivo = DIR_GOLD / f"{tabela}.parquet"
        if not arquivo.is_file():
            raise FileNotFoundError(f"Gold ausente em {arquivo}. Rode src/model.py.")
        con.read_parquet(str(arquivo)).create_view(tabela)

    # Grão de ocorrência. As quatro dimensões têm uma linha por chave.
    con.sql("""
        CREATE VIEW acidentes AS
        SELECT f.id, f.data, d.ano, d.mes, u.uf, u.regiao,
               c.condicao_metereologica AS clima, c.grupo,
               k.classificacao_acidente AS classificacao, k.com_vitimas, f.mortos, f.feridos
        FROM fato_acidente f
        JOIN dim_data d USING (data)
        JOIN dim_uf u USING (uf_sk)
        JOIN dim_clima c USING (clima_sk)
        JOIN dim_classificacao k USING (classificacao_sk)
    """)
    # Grão mês × clima. Juntar ao calendário diário multiplicaria as somas.
    con.sql("""
        CREATE VIEW clima_mes AS
        SELECT f.ano, f.mes, c.condicao_metereologica AS clima, c.grupo,
               f.qtd_acidentes, f.qtd_com_vitimas, f.mortos, f.feridos
        FROM fato_clima_mes f JOIN dim_clima c USING (clima_sk)
    """)
    return con


def sql_metrica(nome, dimensoes, recorte):
    m = METRICAS[nome]
    if not set(dimensoes) <= set(FATOS[m["fato"]]["dimensoes"]):
        raise ValueError(f"{nome} não admite agrupamento por {dimensoes}")
    colunas = "".join(f"{d}, " for d in dimensoes)
    if nome in CONTAGENS_UF:
        chaves = list(dict.fromkeys([*dimensoes, "uf"]))
        pares = sql_metrica("diferenca_pp", chaves, recorte)
        return f"SELECT {colunas}{m['formula']} AS {nome} FROM ({pares}) GROUP BY ALL"
    if "base" not in m:
        return (
            f"SELECT {colunas}{m['formula']} AS {nome} FROM {m['fato']} "
            f"WHERE ({m['filtro']}) AND ({recorte}) GROUP BY ALL"
        )

    if not {"ano", "mes"} <= set(dimensoes) or re.search(r"\b(ano|mes)\b", recorte, re.IGNORECASE):
        raise ValueError(
            f"{nome} exige ano e mes no agrupamento. Filtre o período depois da consulta."
        )
    base = m["base"]
    pares = [f"a.ano * 12 + a.mes = b.ano * 12 + b.mes + {m['deslocamento_meses']}"]
    pares.extend(f"a.{d} = b.{d}" for d in dimensoes if d not in ("ano", "mes"))
    # O mês imediatamente anterior pode faltar. LAG sozinho pularia a lacuna.
    return f"""
        WITH serie AS ({sql_metrica(base, dimensoes, recorte)}),
        pares AS (
            SELECT a.*, a.{base} AS atual, b.{base} AS anterior
            FROM serie a LEFT JOIN serie b ON {" AND ".join(pares)}
        )
        SELECT {colunas}{m["formula"]} AS {nome} FROM pares
    """


def consulta(metricas, agrupamento=(), recorte="TRUE"):
    """Consulta local. O recorte é uma expressão SQL escrita pelo autor do relatório."""
    if isinstance(metricas, str):
        metricas = [metricas]
    if not metricas or len(set(metricas)) != len(metricas):
        raise ValueError("Indique pelo menos uma métrica, sem repetições.")
    partes = [f"({sql_metrica(nome, agrupamento, recorte)})" for nome in metricas]
    # As subconsultas já estão agregadas no mesmo grão antes da junção.
    join = " NATURAL JOIN " if agrupamento else " CROSS JOIN "
    df = conectar().sql("SELECT * FROM " + join.join(partes) + " ORDER BY ALL").df()
    if not agrupamento and len(metricas) == 1:
        return df[metricas[0]].item()
    return df


def por_uf():
    """Volumes de todos os climas e comparação chuva × sol no mesmo mês e UF."""
    chaves = ["ano", "mes", "uf", "regiao"]
    geral = consulta(["com_vitimas_uf", "diferenca_pp"], chaves).set_index(chaves)
    detalhes = consulta(
        ["acidentes_uf", "taxa_vitimas_uf"], chaves + ["clima"], "grupo IN ('chuva', 'sol')"
    )
    for clima in ("chuva", "sol"):
        grupo = detalhes[detalhes.clima == clima].set_index(chaves)
        geral["n_" + clima] = grupo.acidentes_uf.reindex(geral.index, fill_value=0)
        geral["taxa_" + clima] = grupo.taxa_vitimas_uf
    return geral.reset_index()


def conferir():
    """Referência independente em pandas na trusted, sem chaves ou fórmulas da gold."""
    if not TRUSTED.is_file():
        raise FileNotFoundError(f"Trusted ausente em {TRUSTED}. Rode src/transform.py.")
    df = pd.read_parquet(TRUSTED)
    df["ano"], df["mes"] = df.data_inversa.dt.year, df.data_inversa.dt.month
    df["clima"] = df.condicao_metereologica
    df["vitima"] = df.classificacao_acidente.isin(["com vítimas feridas", "com vítimas fatais"])

    mensal = df.groupby(["ano", "mes"]).agg(
        acidentes=("id", "nunique"),
        com_vitimas=("vitima", "sum"),
        taxa_vitimas=("vitima", "mean"),
        mortos=("mortos", "sum"),
        feridos=("feridos", "sum"),
        media_mortos=("mortos", "mean"),
        media_feridos=("feridos", "mean"),
    )
    mensal = mensal.reindex(
        pd.MultiIndex.from_product([mensal.index.levels[0], range(1, 13)], names=["ano", "mes"])
    )
    for nome in CARTOES:
        serie = mensal[nome]
        if nome == "taxa_vitimas":
            mensal[nome + "_mom"] = 100 * serie.diff()
        else:
            mensal[nome + "_mom"] = 100 * serie.diff() / serie.shift().replace(0, float("nan"))
    mensal = mensal.dropna(subset=["acidentes"])
    detalhe = df.groupby(["ano", "mes", "uf", "clima"]).agg(
        acidentes_uf=("id", "nunique"),
        com_vitimas_uf=("vitima", "sum"),
        taxa_vitimas_uf=("vitima", "mean"),
    )
    taxas = detalhe.taxa_vitimas_uf.unstack("clima")
    delta = (100 * (taxas.chuva - taxas.sol)).rename("diferenca_pp")
    contagens = delta.groupby(level=["ano", "mes"]).agg(
        comparaveis="count",
        chuva_maior=lambda x: (x > 0).sum(),
        sol_maior=lambda x: (x < 0).sum(),
        empates=lambda x: (x == 0).sum(),
        sem_par=lambda x: x.isna().sum(),
    )
    referencias = (mensal, detalhe, delta.to_frame(), contagens)
    if set().union(*(ref.columns for ref in referencias)) != set(METRICAS):
        raise AssertionError("Há métricas sem referência de conferência.")
    for esperado in referencias:
        chaves = esperado.index.names
        obtido = consulta(list(esperado.columns), chaves).set_index(chaves)
        pd.testing.assert_frame_equal(
            obtido,
            esperado,
            check_dtype=False,
            check_index_type=False,
            check_exact=False,
            atol=1e-10,
            rtol=1e-10,
        )
    # Verifica também a atribuição de cada condição à fato agregada.
    por_clima = df.groupby(["ano", "mes", "clima"]).agg(
        acidentes=("id", "size"),
        com_vitimas=("vitima", "sum"),
        mortos=("mortos", "sum"),
        feridos=("feridos", "sum"),
    )
    chaves = por_clima.index.names
    obtido = consulta(list(por_clima.columns), chaves).set_index(chaves)
    pd.testing.assert_frame_equal(obtido, por_clima, check_dtype=False, check_index_type=False)


if __name__ == "__main__":
    conferir()
    print(f"Catálogo conferido contra a trusted: {len(FATOS)} fatos e {len(METRICAS)} métricas.")
    print(consulta(CARTOES, ["ano", "mes"]).to_string(index=False))
