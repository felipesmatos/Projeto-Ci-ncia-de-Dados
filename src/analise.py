# Criamos este arquivo para padronizar e agilizar a analise dos dados via querry.
import duckdb
import pandas as pd

con = duckdb.connect()
CSV = "./data/raw/datatran2025.csv"
#CSV = "./data/trusted/acidentes_prf2025.parquet"
coluna_alvo = "classificacao_acidente"

# Carrega o CSV para um DataFrame do Pandas e nas linhas abaixo eu uso esse df para consultas no duckdb.
df_prf = pd.read_csv(CSV, sep=';', encoding='latin1')
#df_prf = pd.read_parquet(CSV)

# Script padrão para verificar a quantidade de valores que uma coluna pode assumir. Foi bastante utilizado para planejar a limpeza.
query = f"""
    SELECT {coluna_alvo}, COUNT(*) AS count, APPROX_COUNT_DISTINCT({coluna_alvo}) AS approx_unique
    FROM df_prf 
    GROUP BY {coluna_alvo}
"""

perfil = con.sql(query).df()
print(perfil)