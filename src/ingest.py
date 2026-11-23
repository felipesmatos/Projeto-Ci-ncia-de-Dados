import json
import os
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import requests

# Identificador da ocorrência na base da PRF. Uma linha com o mesmo id
# já gravada é a mesma ocorrência e não é reescrita.
CHAVE_IDEMOTENCIA = "id"

# 2025 está encerrado e é o único ano que o projeto baixa. Um link fixo
# basta: não há descoberta do href na página, porque o código não busca ano novo.
FONTE_PORTAL = "https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf"
LINK_DRIVE_2025 = "https://drive.google.com/file/d/1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR/view?usp=sharing/download"
ID_DRIVE_2025 = "1-G3MdmHBt6CprDwcW99xxC4BZ2DU5ryR"
ANO = 2025

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


class AcessoNegado(Exception):
    """HTTP 403: acesso negado ou bloqueio no download."""


class LimiteDeTaxa(Exception):
    """HTTP 429: limite de taxa no download."""


class FonteForaDoAr(Exception):
    """Conexão, timeout, DNS ou HTTP 5xx no download."""


class RespostaInesperada(Exception):
    """A resposta chegou, mas não é o ZIP publicado."""


def _anexar_somente_novos(destino: Path, origem: Path, chave: str) -> int:
    """Grava a origem na primeira vez. Nas seguintes, anexa só chaves inéditas.

    O arquivo já existente não é reescrito: linhas conhecidas permanecem
    byte a byte. Retorna a quantidade de linhas anexadas.
    """
    if not destino.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(origem), destino)
        gravado = pd.read_csv(destino, sep=";", encoding="latin1", usecols=[chave])
        return int(gravado[chave].nunique())

    existentes = pd.read_csv(
        destino, sep=";", encoding="latin1", usecols=[chave], dtype={chave: "string"}
    )
    novo = pd.read_csv(origem, sep=";", encoding="latin1", dtype={chave: "string"})
    if chave not in novo.columns:
        raise SystemExit(f"coluna de idempotência '{chave}' ausente em {origem.name}")

    novo = novo.dropna(subset=[chave])
    novo[chave] = novo[chave].str.strip()
    novo = novo.loc[novo[chave] != ""]
    novo = novo.drop_duplicates(subset=[chave], keep="first")
    ja_puxadas = set(existentes[chave].dropna().str.strip())
    novas = novo.loc[~novo[chave].isin(ja_puxadas)]
    if novas.empty:
        return 0

    with destino.open("rb") as arquivo:
        arquivo.seek(0, os.SEEK_END)
        tamanho = arquivo.tell()
        if tamanho:
            arquivo.seek(-1, os.SEEK_END)
            termina_com_quebra = arquivo.read(1) in (b"\n", b"\r")
        else:
            termina_com_quebra = True

    with destino.open("ab") as arquivo:
        if not termina_com_quebra:
            arquivo.write(b"\r\n")
        novas.to_csv(
            arquivo,
            header=False,
            index=False,
            sep=";",
            encoding="latin1",
            lineterminator="\r\n",
        )
    return len(novas)


def _gravar_metadado(csv_path: Path) -> None:
    """Grava data e fonte ao lado do CSV. Não reescreve uma coleta já registrada."""
    meta_path = csv_path.with_suffix(".meta.json")
    if meta_path.exists():
        return
    documento = {
        "arquivo": csv_path.name,
        "coletado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds"),
        "fonte": FONTE_PORTAL,
        "link_arquivo": LINK_DRIVE_2025,
        "ano": ANO,
        "descricao": "Documento CSV de Acidentes 2025 (Agrupados por ocorrência)",
    }
    meta_path.write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"metadado gravado: {meta_path}")


def _incorporar_extraidos(pasta_extraida: Path, pasta_destino: Path, chave: str) -> None:
    for caminho in sorted(pasta_extraida.rglob("*")):
        if not caminho.is_file():
            continue
        destino = pasta_destino / caminho.relative_to(pasta_extraida)
        if caminho.suffix.lower() != ".csv":
            if destino.exists():
                print(f"já presente, mantido sem alteração: {destino}")
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(caminho), destino)
            print(f"arquivo gravado: {destino}")
            continue

        antes = destino.exists()
        n = _anexar_somente_novos(destino, caminho, chave)
        if not antes:
            print(f"primeira carga: {n} linhas em {destino} (chave '{chave}')")
        elif n == 0:
            print(f"nenhuma linha nova pela chave '{chave}'; {destino} permanece igual")
        else:
            print(f"{n} linhas novas anexadas pela chave '{chave}'; linhas já gravadas intactas")
        _gravar_metadado(destino)


def _classificar_http(status: int, contexto: str) -> None:
    if status == 403:
        raise AcessoNegado(f"Acesso negado (403) {contexto}.")
    if status == 429:
        raise LimiteDeTaxa(f"Limite de taxa (429) {contexto}.")
    if status >= 500:
        raise FonteForaDoAr(f"Fonte fora do ar (HTTP {status}) {contexto}.")
    if status != 200:
        raise RespostaInesperada(f"Falha no download: HTTP {status} {contexto}.")


def _baixar_zip(destino: Path) -> None:
    """Baixa o ZIP de 2025 pelo id fixo do Drive e separa 403, 429 e fonte fora do ar."""
    url = (
        "https://drive.usercontent.google.com/download"
        f"?id={ID_DRIVE_2025}&export=download&confirm=t"
    )
    contexto = "ao baixar o ZIP de acidentes 2025 no Drive"
    try:
        resposta = requests.get(url, headers=HEADERS, timeout=180)
    except requests.Timeout as erro:
        raise FonteForaDoAr(f"Fonte fora do ar (timeout) {contexto}.") from erro
    except requests.ConnectionError as erro:
        raise FonteForaDoAr(f"Fonte fora do ar (conexão ou DNS) {contexto}.") from erro

    _classificar_http(resposta.status_code, contexto)
    if not resposta.content.startswith(b"PK"):
        raise RespostaInesperada(
            "O Drive respondeu HTTP 200 com HTML, não com o ZIP de acidentes 2025. Nada foi gravado."
        )
    destino.write_bytes(resposta.content)


def baixar_dados_prf(chave_idempotencia=CHAVE_IDEMOTENCIA):
    pasta_destino = Path("./data/raw")
    pasta_destino.mkdir(parents=True, exist_ok=True)
    print(f"[{ANO}] Ano encerrado: link fixo do Drive, sem descobrir o href na página.")
    print(f"[{ANO}] Fonte: {FONTE_PORTAL}")
    print(f"[{ANO}] Arquivo: {LINK_DRIVE_2025}")
    print(f"[{ANO}] Idempotência pela coluna '{chave_idempotencia}'")

    with tempfile.TemporaryDirectory() as tmp:
        caminho_data = Path(tmp) / "acidentes_prf_2025.zip"
        print(f"[{ANO}] Iniciando o download...")
        _baixar_zip(caminho_data)
        print(f"[{ANO}] Download finalizado.")
        print(f"[{ANO}] Descompactando...")

        pasta_extraida = Path(tmp) / "extraido"
        pasta_extraida.mkdir()
        try:
            with zipfile.ZipFile(caminho_data, "r") as zip_ref:
                zip_ref.extractall(pasta_extraida)
        except zipfile.BadZipFile as erro:
            raise RespostaInesperada(
                f"[{ANO}] O arquivo baixado não é um ZIP válido."
            ) from erro

        print(f"[{ANO}] Arquivos extraídos. Incorporando sem duplicar linhas já puxadas.")
        _incorporar_extraidos(pasta_extraida, pasta_destino, chave_idempotencia)

    return str(pasta_destino)


if __name__ == "__main__":
    baixar_dados_prf(chave_idempotencia=CHAVE_IDEMOTENCIA)
