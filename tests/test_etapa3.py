"""Testes independentes de rede. A integração usa os Parquet gerados pelo pipeline."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

import analise
import catalogo
import painel


class AnaliseTest(unittest.TestCase):
    def test_direcao_magnitude_e_significancia(self):
        decidir = analise.veredito
        self.assertEqual(decidir("taxa_vitimas", -5, -3, 0.01), analise.SIM)
        self.assertEqual(decidir("taxa_vitimas", 3, 5, 0.01), analise.NAO)
        self.assertEqual(decidir("media_feridos", 0.06, 0.08, 0.01), analise.SIM)
        self.assertEqual(decidir("media_feridos", 0.01, 0.08, 0.01), analise.INCERTO)
        self.assertEqual(decidir("media_mortos", 0.02, 0.03, 0.06), analise.INCERTO)
        self.assertEqual(decidir("maioria_ufs", -30, 15, 0.4), analise.INCERTO)

    def test_corte_tempo_clima_e_semente(self):
        linhas = pd.DataFrame(
            {
                "data_inversa": pd.to_datetime(["2025-12-01", "2025-12-31"] * 2),
                "condicao_metereologica": ["chuva", "chuva", "sol", "sol"],
                "uf": ["MA"] * 4,
                "classificacao_acidente": ["sem vítimas", "com vítimas feridas"] * 2,
                "mortos": [0] * 4,
                "feridos": [0, 2, 0, 1],
            }
        )
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "teste.parquet"
            linhas.to_parquet(caminho)
            original = analise.analisar(caminho)
            misturado = pd.concat(
                [
                    linhas,
                    linhas.assign(data_inversa=pd.Timestamp("2025-11-30")),
                    linhas.assign(data_inversa=pd.Timestamp("2026-01-01")),
                    linhas.assign(condicao_metereologica="céu claro"),
                ],
                ignore_index=True,
            )
            misturado.to_parquet(caminho)
            self.assertEqual(original, analise.analisar(caminho))
        self.assertEqual(original["amostras"]["sol"]["acidentes"], 2)
        self.assertEqual(original["testes"]["taxa_vitimas"]["a"], 50)
        self.assertEqual(original["testes"]["media_feridos"]["diferenca"], 0.5)

    def test_empate_e_uf_sem_par(self):
        base = pd.DataFrame(
            {
                "uf": ["MA", "MA", "PA", "PA", "PI"],
                "condicao_metereologica": ["chuva", "sol", "chuva", "sol", "chuva"],
                "com_vitimas": [1, 1, 1, 0, 1],
            }
        )
        resultado = analise.comparar_ufs(base)
        self.assertEqual(resultado["comparaveis"], 2)
        self.assertEqual(resultado["empates"], 1)
        self.assertEqual(resultado["ufs_chuva_maior"], ["PA"])
        self.assertEqual(resultado["ufs_com_um_clima"], ["PI"])
        self.assertEqual(resultado["diferenca"], 0)

    def test_agrupamento_incompativel(self):
        with self.assertRaisesRegex(ValueError, "agrupamento"):
            catalogo.consulta("acidentes", ["uf"])
        with self.assertRaisesRegex(ValueError, "período"):
            catalogo.consulta("mortos_mom", ["ano", "mes"], "mes=12")


@unittest.skipUnless(
    catalogo.TRUSTED.exists() and catalogo.DIR_GOLD.exists(),
    "Gere a trusted e a gold para testar a integração",
)
class IntegracaoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = painel.montar_visoes()
        cls.meses = cls.dados["periodos"]

    def test_conferencia_independente(self):
        catalogo.conferir()

    def test_painel_e_analise_concordam_em_dezembro(self):
        dezembro = self.meses[-1]
        analitico = analise.analisar()
        for clima, coluna in [("chuva", "a"), ("sol", "b")]:
            grupo = dezembro["clima"][clima]
            for nome, valor in analitico["amostras"][clima].items():
                self.assertEqual(grupo[nome], valor)
            for chave in ["media_mortos", "media_feridos", "taxa_vitimas"]:
                escala = 100 if chave == "taxa_vitimas" else 1
                self.assertAlmostEqual(grupo[chave] * escala, analitico["testes"][chave][coluna])
        for campo in ("comparaveis", "chuva_maior", "empates"):
            self.assertEqual(dezembro["resumo"][campo], analitico["testes"]["maioria_ufs"][campo])

    def test_cartoes_e_meses(self):
        json.dumps(self.dados, allow_nan=False)
        self.assertEqual([p["mes"] for p in self.meses], list(range(1, 13)))
        self.assertTrue(4 <= len(self.dados["cartoes"]) <= 7)
        for chave in self.dados["cartoes"]:
            self.assertIsNone(self.meses[0]["geral"][chave + "_mom"])
        for anterior, atual in zip(self.meses, self.meses[1:], strict=False):
            a, b = atual["geral"], anterior["geral"]
            self.assertEqual(sum(u["com_vitimas_uf"] for u in atual["ufs"]), a["com_vitimas"])
            for chave in self.dados["cartoes"]:
                esperado = (
                    a[chave] - b[chave] if chave == "taxa_vitimas" else a[chave] / b[chave] - 1
                )
                self.assertAlmostEqual(a[chave + "_mom"], 100 * esperado)


if __name__ == "__main__":
    unittest.main()
