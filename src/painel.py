"""Prepara as quatro abas do painel local usando apenas as métricas do catálogo."""

import json
from pathlib import Path

import pandas as pd

from catalogo import CARTOES, CONTAGENS_UF, METRICAS, consulta, por_uf
from model import MESES

DESTINO = Path(__file__).resolve().parents[1] / "painel/visoes.js"
ANO = 2025
CLIMAS = ["chuva", "sol"]
MEDIAS = ["media_mortos", "media_feridos"]


def titulo_geral(nome, geral):
    variacao = geral["com_vitimas_mom"]
    if pd.isna(variacao):
        volume = f"{geral['com_vitimas']:,}".replace(",", ".")
        return f"{volume} acidentes com vítimas em {nome}"
    if variacao == 0:
        return f"Acidentes com vítimas se mantêm estáveis em {nome}"
    sentido = "sobem" if variacao > 0 else "caem"
    delta = f"{abs(variacao):.2f}".replace(".", ",")
    return f"Acidentes com vítimas {sentido} {delta}% em {nome}"


def titulos(mes, geral, clima, resumo):
    nome = MESES[mes - 1]
    chuva, sol = clima["chuva"], clima["sol"]
    n, total = resumo["chuva_maior"], resumo["comparaveis"]
    return {
        "geral": titulo_geral(nome, geral),
        "clima": (
            f"{chuva['com_vitimas']} acidentes com vítimas na chuva e {sol['com_vitimas']} no sol"
        ),
        "gravidade": titulo_gravidade(nome, chuva, sol),
        "ufs": f"A taxa de acidentes com vítimas foi maior na chuva em {n} de {total} UFs",
    }


def titulo_gravidade(nome, chuva, sol):
    if all(chuva[m] > sol[m] for m in MEDIAS):
        return f"Em {nome}, houve mais mortos e feridos por acidente na chuva"
    if all(chuva[m] < sol[m] for m in MEDIAS):
        return f"Em {nome}, houve mais mortos e feridos por acidente no sol"
    comparacao = "maior" if chuva["media_mortos"] > sol["media_mortos"] else "menor"
    if chuva["media_mortos"] == sol["media_mortos"]:
        comparacao = "igual à do sol"
    return f"Em {nome}, a média de mortos por acidente na chuva foi {comparacao}"


def montar_visoes():
    derivadas = [k + "_mom" for k in CARTOES]
    mensal = consulta(CARTOES + derivadas, ["ano", "mes"])
    mensal = mensal[mensal.ano == ANO].set_index("mes")
    climas = consulta(
        CARTOES + MEDIAS, ["mes", "clima"], f"ano = {ANO} AND grupo IN ('chuva', 'sol')"
    )
    estados = por_uf()
    estados = estados[estados.ano == ANO]
    resumos = consulta(list(CONTAGENS_UF), ["mes"], f"ano = {ANO}").set_index("mes")
    periodos = []
    for mes, linha in mensal.to_dict("index").items():
        clima = climas[climas.mes == mes].drop(columns="mes").set_index("clima").to_dict("index")
        if not all(c in clima for c in CLIMAS):
            raise ValueError(f"Mês {mes} sem os dois climas nacionais na gold.")
        ufs = estados[estados.mes == mes].drop(columns=["ano", "mes"])
        resumo = resumos.loc[mes].to_dict()
        periodos.append(
            {
                "mes": mes,
                "nome": MESES[mes - 1],
                "titulos": titulos(mes, linha, clima, resumo),
                "geral": {k: None if pd.isna(v) else round(v, 10) for k, v in linha.items()},
                "clima": clima,
                "resumo": resumo,
                "ufs": json.loads(
                    ufs.sort_values(["com_vitimas_uf", "uf"], ascending=[False, True]).to_json(
                        orient="records"
                    )
                ),
            }
        )
    if [p["mes"] for p in periodos] != list(range(1, 13)):
        raise ValueError(f"Esperados os 12 meses de {ANO} na gold.")
    return {
        "ano": ANO,
        "periodos": periodos,
        "cartoes": CARTOES,
        "metricas": {
            k: {
                "rotulo": METRICAS[k]["rotulo"],
                "unidade": METRICAS[k]["unidade"],
                "variacao": METRICAS[k + "_mom"]["comparacao"] if k in CARTOES else None,
                "objetivo": METRICAS[k]["objetivo"],
            }
            for k in CARTOES + MEDIAS
        },
    }


def main():
    dados = montar_visoes()
    DESTINO.parent.mkdir(exist_ok=True)
    conteudo = json.dumps(dados, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    DESTINO.write_text(f"window.VISOES = {conteudo};\n", encoding="utf-8")
    ultimo, anterior = dados["periodos"][-1], dados["periodos"][-2]
    print(f"{DESTINO.name} | {ultimo['nome']} e {anterior['nome']} de {ANO}")
    for chave in CARTOES:
        unidade = dados["metricas"][chave]["variacao"]
        formato = ".2%" if METRICAS[chave]["unidade"] == "%" else "d"
        print(
            f"{chave:16} {ultimo['geral'][chave]:>10{formato}} {anterior['geral'][chave]:>10{formato}}"
            f"   {ultimo['geral'][chave + '_mom']:+.2f} {unidade}"
        )
    for titulo in ultimo["titulos"].values():
        print(titulo)
    print(f"Abra {DESTINO.with_name('painel.html')}")


if __name__ == "__main__":
    main()
