from pathlib import Path

import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

DIR_RAW = Path("./data/raw")
TRUSTED = Path("./data/trusted/acidentes_prf2025.parquet")
QUARENTENA = Path("./data/quarentena/rejeitados_prf2025.parquet")

def sem_vitimas_implica_zero(df: pd.DataFrame) -> pd.Series:
    """'Sem Vítimas' só fecha com mortos = 0 e feridos = 0.

    No CSV de 2025 as 11.138 linhas 'Sem Vítimas' cumprem isso, sem exceção.
    A comparação ignora maiúsculas porque a higienização já deixa o rótulo em minúsculas.
    """
    rotulo = df["classificacao_acidente"].str.strip().str.lower()
    sem_vitimas = rotulo.eq("sem vítimas")
    return ~sem_vitimas | ((df["mortos"].eq(0)) & (df["feridos"].eq(0)))


CONTRATO = DataFrameSchema(
    columns={
        "id": Column(int, nullable=False, unique=True),
        # A estrela do gold e o corte temporal da exploração saem da trusted.
        # Sem o dia aqui, a dimensão de data teria de voltar no CSV bruto.
        "data_inversa": Column(pa.DateTime, nullable=False),
        "uf": Column(str, nullable=False),
        "condicao_metereologica": Column(str, nullable=False),
        "classificacao_acidente": Column(str, nullable=False),
        "mortos": Column( 'int8', Check.greater_than_or_equal_to(0,error="mortos_negativo"), nullable=False), # mortos < 0 é o mundo perfeito, infelizmente ele não existe :c
        "feridos": Column('int8', Check.greater_than_or_equal_to(0, error="feridos_negativo"), nullable=False) # Feridos segue a mesma lógica de mortos, não existe feridos negativos
    },
    checks=[
        Check(sem_vitimas_implica_zero, error="sem_vitimas_com_mortos_ou_feridos"),
    ],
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

def higienizar(df: pd.DataFrame) -> pd.DataFrame:
    colunas_alvo = [
        "id",
        "data_inversa",
        "uf",
        "condicao_metereologica",
        "classificacao_acidente",
        "mortos",
        "feridos",
    ]
    ausentes = [c for c in colunas_alvo if c not in df.columns]
    if ausentes:
        raise SystemExit(f"coluna ausente no CSV: {', '.join(ausentes)}")

    # Filtramos mantendo apenas as colunas que definimos.
    # data_inversa no DATATRAN vem como AAAA-MM-DD. Dia inválido vira nulo
    # e o contrato manda a linha para a quarentena.
    df_higienizado = df[colunas_alvo].copy()
    return df_higienizado.assign(
        data_inversa=pd.to_datetime(
            df_higienizado["data_inversa"], errors="coerce"
        ).dt.normalize(),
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

    # Condição meteorológica: neve e granizo saem da base. Em 2025 há 1 neve
    # (id 716474, mortos 0, feridos 1) e nenhum granizo.

    # Classificação: o CSV traz um único NA (id 652519), com 1 morto e 1 ferido.
    # O pandas lê esse token como nulo. A linha vira "com vítimas fatais".
    
    df["classificacao_acidente"] = df["classificacao_acidente"].fillna("com vítimas fatais")
    df.loc[df["classificacao_acidente"].isin(["none", "null", ""]), "classificacao_acidente"] = "com vítimas fatais"

    base = df[
        (~df["condicao_metereologica"].isin(["neve", "granizo"])) &
        (df["condicao_metereologica"].notna())
    ].copy()

    # Corte por valor, não por frequência: fica na base quem tem até 6 mortos e até 13 feridos.
    # O 6 de mortos tem 3 ocorrências e permanece. Acima de 6 a frequência cai para 2 ou menos.
    # O 13 de feridos é uma escolha: 13 aparece 6 vezes e 15 aparece 7, então o dado não impõe o ponto.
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
    tratado, quarentena = tratar(higienizar(carregar(DIR_RAW)))
    aprovado, reprovado = validar(tratado)

    rejeitado = pd.concat([quarentena, reprovado], ignore_index=True)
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