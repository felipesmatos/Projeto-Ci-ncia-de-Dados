"""Leva o dado de acidentes da PRF de data/raw/ para data/trusted/, validando na fronteira.

Dependencias: uv add pandas pyarrow pandera
"""

from pathlib import Path

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

DIR_RAW = Path("./data/raw")
TRUSTED = Path("./data/trusted/acidentes_prf2025.parquet")
QUARENTENA = Path("./data/quarentena/rejeitados_prf2025.parquet")

CONTRATO = DataFrameSchema(
    columns={
        "id": Column(int, nullable=False, unique=True),
        "uf": Column(str, nullable=False),
        "condicao_metereologica": Column(str, nullable=False),
        "classificacao_acidente": Column(str, nullable=False),
        "mortos": Column( 'int8', Check.greater_than_or_equal_to(0,error="mortos_negativo"), nullable=False), # mortos < 0 é o mundo perfeito, infelizmente ele não existe :c
        "feridos": Column('int8', Check.greater_than_or_equal_to(0, error="feridos_negativo"), nullable=False) # Feridos segue a mesma lógica de mortos, não existe feridos negativos
    },
    coerce=True,
    strict=True,
)


def carregar(diretorio: Path) -> pd.DataFrame:
    candidatos = sorted(diretorio.glob("*.csv"))
    if not candidatos:
        raise SystemExit(f"nenhum arquivo .csv em {diretorio.resolve()}")
        
    # Adicionado encoding para acentos em PT-BR e separador de ponto e vírgula
    df = pd.read_csv(candidatos[0], encoding="latin1", sep=";")
    return df.drop_duplicates().reset_index(drop=True)

# Para nosso df ignoramos a função ler_data() disposta no exemplo, já que não teremos valores que precisem ajustar seus formatos.

def higienizar(df: pd.DataFrame) -> pd.DataFrame:
    colunas_alvo = [
        'id', 'uf', 'condicao_metereologica', 
        'classificacao_acidente', 'mortos', 'feridos'
    ]
    # Filtramos mantendo apenas as colunas que definimos
    df_higienizado = df[[c for c in colunas_alvo if c in df.columns]].copy()
    
    return df_higienizado.assign(
        uf=df_higienizado["uf"].str.strip().str.upper(),
        condicao_metereologica=df_higienizado["condicao_metereologica"].str.strip().str.lower(),
        classificacao_acidente=df_higienizado["classificacao_acidente"].str.strip().str.lower(),
    )

def tratar(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = df.assign(
        mortos=df["mortos"].fillna(0).astype('int8'),
        feridos=df["feridos"].fillna(0).astype('int8'),
    )
    # A mudança acima foi feita pois nos arquivos as colunas mortos e feridos são conisderas bigint, o que não faz sentido já que o maior valor que elas assumem sequer chega na casa das centenas. então decidimos fazer essa mudança de tipo para otimizar processamento no futuro caso  seja necessário.

    # Condição meteorologica: Decidimos eliminar a linha em que essa coluna assume os valores 'neve' e 'granizojá que isso, somando os dois, só ocorre cinco vezes.
    # CLassificação do acidente: Esse campo possui somente uma linha em que ele assume um valor 'none', então estmos apagando esse valor.
    # Elimina dados impossíveis, corrompidos ou estatisticamente irrelevantes
    base = df[
        (~df["condicao_metereologica"].isin(["neve", "granizo"])) &
        (~df["classificacao_acidente"].isin(["none", "null", ""])) &
        (df["condicao_metereologica"].notna()) &
        (df["classificacao_acidente"].notna())
    ].copy()

    # Nessa situaçáo estavamos indecisos quanto aos outliers já que boa parte deles possui somente uma ocorrẽncia, mas podem possuir valor para nossa analise quando tratamos da fatalidade de um acidente. Portanto decimos quarentenar esses outliers usando como regra a quantidade de vezes que aparecem. Essa regra funcionou bem para 'mortos' onde as ocorrencias dispencam após 6 mortos, mas para 'feridos' ainda temos valores de ocorrẽncias não tão baixos depois do limite de 13.
    quarentena = (base["mortos"] > 6) | (base["feridos"] > 13)

    quarentenado = base[quarentena].assign(motivo="acidente_extremo_isolado")
    tratado = base[~quarentena].copy()

    return tratado, quarentenado


def validar(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    reprovados = [df.iloc[0:0].assign(motivo=pd.Series(dtype=str))]
    while True:
        try:
            return CONTRATO.validate(df, lazy=True), pd.concat(reprovados)
        except pa.errors.SchemaErrors as erro:
            falhas = erro.failure_cases
        de_linha = falhas.dropna(subset=["index"])
        if de_linha.empty:
            raise SystemExit(
                "contrato quebrado na estrutura, nada foi gravado:\n"
                + falhas[["column", "check", "failure_case"]].to_string(index=False)
            )
        motivo = de_linha.groupby("index")["check"].agg(lambda s: ", ".join(sorted(set(s))))
        reprovados.append(df.loc[motivo.index].assign(motivo=motivo))
        df = df.drop(index=motivo.index)


def main() -> None:
    tratado, quarentena_regras = tratar(higienizar(carregar(DIR_RAW)))
    aprovado, reprovado_contrato = validar(tratado)

    # Une a quarentena das regras de negócio com os erros estruturais pegos pelo Pandera
    rejeitado = pd.concat([quarentena_regras, reprovado_contrato], ignore_index=True)
    rejeitado["detectado_em"] = pd.Timestamp.now(tz="UTC")

    TRUSTED.parent.mkdir(parents=True, exist_ok=True)
    aprovado.to_parquet(TRUSTED, index=False)

    if len(rejeitado):
        QUARENTENA.parent.mkdir(parents=True, exist_ok=True)
        rejeitado.to_parquet(QUARENTENA, index=False)

    print(f"trusted:    {len(aprovado):4d} linhas  ->  {TRUSTED}")
    print(f"quarentena: {len(rejeitado):4d} linhas  ->  {QUARENTENA}")
    for motivo, n in rejeitado["motivo"].value_counts().items():
        print(f"  {motivo:36} {n}")


if __name__ == "__main__":
    main()