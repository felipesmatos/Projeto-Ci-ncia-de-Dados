"""Teste das previsões da seção 5 de analises/exploracao.qmd na parte guardada."""

import json
from math import comb, sqrt
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
TRUSTED = RAIZ / "data/trusted/acidentes_prf2025.parquet"
SAIDA = RAIZ / "analises/resultados.json"
INICIO, FIM = "2025-12-01", "2026-01-01"
SEMENTE = 20251201
REPETICOES = 20_000
ALFA = 0.05

# Antes de ler dezembro: magnitudes que justificariam rever o planejamento.
# São escolhas operacionais deste projeto, sem meta oficial atribuída à PRF.
# H1: 2 acidentes com vítimas a cada 100 ocorrências.
# H2: 1 morte ou 5 feridos a cada 100 ocorrências, por desfecho.
# H3: 10 p.p. de distância da maioria simples para rever a abrangência territorial.
# Cada entrada traz o mínimo, a unidade de exibição e o sinal previsto.
COMPARACOES = {
    "taxa_vitimas": (2.0, "p.p.", -1),
    "media_mortos": (0.01, "morto/acidente", 1),
    "media_feridos": (0.05, "ferido/acidente", 1),
    "maioria_ufs": (10.0, "p.p.", -1),
}
HIPOTESES = {
    "H1": "A taxa de acidentes com vítimas na chuva não supera a do sol.",
    "H2": "As médias de mortos e de feridos por acidente são ambas maiores na chuva.",
    "H3": "A chuva não supera a taxa de vítimas do sol na maioria das UFs comparáveis.",
}
SIM, NAO, INCERTO = "confirmada", "não confirmada", "os dados não decidem"


def veredito(chave, inferior, superior, p):
    """Exige evidência estatística e IC inteiro além do mínimo, em um dos sentidos."""
    minimo, _, sinal = COMPARACOES[chave]
    if p < ALFA and (inferior >= minimo or superior <= -minimo):
        return SIM if (inferior > 0) == (sinal > 0) else NAO
    return INCERTO


def resultado(chave, a, b, inferior, superior, p):
    minimo, unidade, _ = COMPARACOES[chave]
    return {
        "grupos": ["% de UFs com taxa maior na chuva", "maioria simples (%)"]
        if chave == "maioria_ufs"
        else ["chuva", "sol"],
        "a": float(a),
        "b": float(b),
        "diferenca": float(a - b),
        "ic95": [float(inferior), float(superior)],
        "p_valor": float(p),
        "minimo": minimo,
        "unidade": unidade,
        "veredito": veredito(chave, inferior, superior, p),
    }


def comparar(chave, chuva, sol, rng):
    """Bootstrap por clima e teste bilateral de permutação da diferença das médias."""
    n, m = len(chuva), len(sol)
    fator = 100 if chave == "taxa_vitimas" else 1
    # Como os desfechos são inteiros pequenos, reamostrar as frequências
    # equivale a sortear ocorrências, sem alocar uma matriz de todos os ids.
    valores = np.arange(max(chuva.max(), sol.max()) + 1)
    a = np.bincount(chuva, minlength=len(valores))
    b = np.bincount(sol, minlength=len(valores))
    boot_a = rng.multinomial(n, a / n, size=REPETICOES) @ valores
    boot_b = rng.multinomial(m, b / m, size=REPETICOES) @ valores
    ic = np.quantile(fator * (boot_a / n - boot_b / m), [ALFA / 2, 1 - ALFA / 2])

    # H0: rótulos intercambiáveis. Redistribuir sem reposição mantém n e m.
    # Comparar numeradores inteiros inclui empates sem erro de arredondamento.
    soma_a = rng.multivariate_hypergeometric(a + b, n, size=REPETICOES) @ valores
    soma_b = chuva.sum() + sol.sum() - soma_a
    observado = abs(chuva.sum() * m - sol.sum() * n)
    extremos = np.count_nonzero(abs(soma_a * m - soma_b * n) >= observado)
    p = (1 + extremos) / (1 + REPETICOES)
    return resultado(chave, fator * chuva.mean(), fator * sol.mean(), *ic, p)


def comparar_ufs(base):
    """H3 mede a fração de UFs com taxa estritamente maior na chuva, contra 50%."""
    grupos = base.groupby(["uf", "condicao_metereologica"])["com_vitimas"]
    totais = grupos.size().unstack(fill_value=0)
    vitimas = grupos.sum().unstack(fill_value=0)
    ambas = (totais.chuva > 0) & (totais.sol > 0)
    n = int(ambas.sum())
    if not n:
        raise ValueError("Dezembro sem UF com acidentes nos dois climas.")
    # Produto cruzado evita arredondar taxas. Empates ficam no denominador.
    saldo = vitimas.chuva * totais.sol - vitimas.sol * totais.chuva
    k = int((saldo[ambas] > 0).sum())
    fracao = k / n
    # Intervalo de Wilson e teste binomial bilateral exato com H0: probabilidade 1/2.
    z = NormalDist().inv_cdf(1 - ALFA / 2)
    centro = (k + z**2 / 2) / (n + z**2)
    margem = z * sqrt(n * fracao * (1 - fracao) + z**2 / 4) / (n + z**2)
    p = min(1, 2 * sum(comb(n, i) for i in range(min(k, n - k) + 1)) / 2**n)
    return {
        **resultado(
            "maioria_ufs",
            100 * fracao,
            50,
            100 * (centro - margem - 0.5),
            100 * (centro + margem - 0.5),
            p,
        ),
        "comparaveis": n,
        "chuva_maior": k,
        "empates": int((saldo[ambas] == 0).sum()),
        "ufs_chuva_maior": saldo.index[ambas & (saldo > 0)].tolist(),
        "ufs_com_um_clima": totais.index[~ambas].tolist(),
    }


def analisar(trusted=TRUSTED):
    if not trusted.is_file():
        raise FileNotFoundError(f"Trusted ausente em {trusted}. Rode src/transform.py.")
    base = pd.read_parquet(
        trusted,
        filters=[
            ("data_inversa", ">=", pd.Timestamp(INICIO)),
            ("data_inversa", "<", pd.Timestamp(FIM)),
            ("condicao_metereologica", "in", ["chuva", "sol"]),
        ],
    )
    base["com_vitimas"] = base.classificacao_acidente.ne("sem vítimas").astype("int64")
    chuva = base[base.condicao_metereologica == "chuva"]
    sol = base[base.condicao_metereologica == "sol"]
    if min(len(chuva), len(sol)) < 2:
        raise ValueError("Dezembro precisa de pelo menos dois acidentes em cada clima.")
    rng = np.random.default_rng(SEMENTE)
    testes = {}
    for chave, coluna in [
        ("taxa_vitimas", "com_vitimas"),
        ("media_mortos", "mortos"),
        ("media_feridos", "feridos"),
    ]:
        testes[chave] = comparar(
            chave, chuva[coluna].to_numpy(dtype="int64"), sol[coluna].to_numpy(dtype="int64"), rng
        )
    testes["maioria_ufs"] = comparar_ufs(base)
    # Conjunção: basta uma contradição para derrubar H2. É preciso confirmar ambas.
    h2 = {testes[c]["veredito"] for c in ("media_mortos", "media_feridos")}
    return {
        "inicio": INICIO,
        "fim_exclusivo": FIM,
        "semente": SEMENTE,
        "repeticoes": REPETICOES,
        "alfa": ALFA,
        "amostras": {
            nome: {"acidentes": len(df), "com_vitimas": int(df.com_vitimas.sum())}
            for nome, df in [("chuva", chuva), ("sol", sol)]
        },
        "testes": testes,
        "previsoes": HIPOTESES,
        "vereditos": {
            "H1": testes["taxa_vitimas"]["veredito"],
            "H2": NAO if NAO in h2 else SIM if h2 == {SIM} else INCERTO,
            "H3": testes["maioria_ufs"]["veredito"],
        },
    }


def main():
    dados = analisar()
    print(f"Dezembro de 2025 | semente {SEMENTE} | {REPETICOES} reamostragens")
    for clima, grupo in dados["amostras"].items():
        print(f"{clima}: {grupo['com_vitimas']} com vítimas de {grupo['acidentes']} acidentes")
    print("A - B: chuva - sol. Para H3, % de UFs com chuva acima do sol - 50%.")
    for chave, r in dados["testes"].items():
        if chave == "maioria_ufs":
            print(f"{r['chuva_maior']} de {r['comparaveis']} UFs. Empates: {r['empates']}.")
        lo, hi = r["ic95"]
        print(
            f"{chave} ({r['unidade']}) | mínimo {r['minimo']} | A {r['a']:.4f} "
            f"| B {r['b']:.4f} | diferença {r['diferenca']:+.4f} "
            f"| IC 95% [{lo:+.4f}, {hi:+.4f}] | p = {r['p_valor']:.5f} | {r['veredito']}"
        )
    for chave, previsao in HIPOTESES.items():
        print(f"{chave} | Previsão: {previsao} Veredito: {dados['vereditos'][chave]}.")
    SAIDA.write_text(
        json.dumps(dados, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Resultados em {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
