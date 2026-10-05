import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup
import gdown
<<<<<<< Updated upstream
import re
import os

def baixar_dados_prf(ano, palavra_chave="multa"):
=======

# Identificador da ocorrência na base da PRF. Uma linha com o mesmo id
# já gravada é a mesma ocorrência e não é reescrita.
CHAVE_IDEMOTENCIA = "id"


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


def baixar_dados_prf(ano, palavra_chave, chave_idempotencia=CHAVE_IDEMOTENCIA):
>>>>>>> Stashed changes
    url_portal = "https://www.gov.br/prf/pt-br/acesso-a-informacao/dados-abertos/dados-abertos-da-prf"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
    }

    pasta_destino = Path("./data/raw")
    pasta_destino.mkdir(parents=True, exist_ok=True)
    print(f"[{ano}] Acessando o portal da PRF...")
    print(f"[{ano}] Idempotência pela coluna '{chave_idempotencia}'")

    try:
        resposta = requests.get(url_portal, headers=headers)
        resposta.raise_for_status()
    except Exception as e:
        print(f"Erro ao acessar o portal: {e}")
        return None

    soup = BeautifulSoup(resposta.content, "html.parser")
    link_download = None

    # o objetivo aqui é procurar todas as linhas da tabela e achar uma que se encaixe nos requisistos
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")

        if len(tds) >= 2:
            descricao = tds[0].get_text(strip=True).lower()

            if str(ano) in descricao and (palavra_chave in descricao or "infrac" in descricao):
                link_tag = tds[1].find("a", href=True)
                # aqui ele achou a linha que se encaixa e está verificando se tem o link de download
                if link_tag:
                    link_download = link_tag["href"]
                    break

    if not link_download:
        print(f"[{ano}] Link de download não encontrado na página para o ano {ano}.")
        return None

    # os prints são para ter maior controle das operações e para debug
    print(f"[{ano}] Link encontrado: {link_download}")
<<<<<<< Updated upstream
    nome_arquivo = f"infracoes_prf_{ano}.zip"
    caminho_data = os.path.join(pasta_destino, nome_arquivo)
    print(f"[{ano}] Iniciando o download de {nome_arquivo} para {caminho_data}...")
=======
    nome_arquivo = f"{palavra_chave}_prf_{ano}.zip"
>>>>>>> Stashed changes

    # como os arquivos estão hospedados no drive, estamos utilizando a biblioteca gdown para fazer o download
    try:
<<<<<<< Updated upstream
        match = re.search(r'/d/([a-zA-Z0-9_-]+)', link_download)
        
        if match:
            id_arquivo = match.group(1)
            gdown.download(id=id_arquivo, output=caminho_data, quiet=False)
        else:
            gdown.download(url=link_download, output=caminho_data, quiet=False)
            
        print(f"[{ano}] Download finalizado: {caminho_data}\n")
        return caminho_data
    
=======
        with tempfile.TemporaryDirectory() as tmp:
            caminho_data = os.path.join(tmp, nome_arquivo)
            print(f"[{ano}] Iniciando o download de {nome_arquivo}...")

            match = re.search(r"/d/([a-zA-Z0-9_-]+)", link_download)
            if match:
                id_arquivo = match.group(1)
                gdown.download(id=id_arquivo, output=caminho_data, quiet=False)
            else:
                gdown.download(url=link_download, output=caminho_data, quiet=False)

            print(f"[{ano}] Download finalizado.\n")
            print(f"[{ano}] Descompactando {nome_arquivo}...")

            pasta_extraida = Path(tmp) / "extraido"
            pasta_extraida.mkdir()
            try:
                with zipfile.ZipFile(caminho_data, "r") as zip_ref:
                    zip_ref.extractall(pasta_extraida)
            except zipfile.BadZipFile:
                print(f"[{ano}] Erro: {nome_arquivo} não é um zip válido.\n")
                return None

            print(f"[{ano}] Arquivos extraídos. Incorporando sem duplicar linhas já puxadas.\n")
            _incorporar_extraidos(pasta_extraida, pasta_destino, chave_idempotencia)

        return str(pasta_destino)

>>>>>>> Stashed changes
    except Exception as e:
        print(f"[{ano}] Erro durante o download com gdown: {e}\n")
        return None


<<<<<<< Updated upstream
anos_desejados = [2023, 2024]
=======
if __name__ == "__main__":
    anos_desejados = [2025]
>>>>>>> Stashed changes

    for ano in anos_desejados:
        baixar_dados_prf(ano, palavra_chave="acidentes", chave_idempotencia=CHAVE_IDEMOTENCIA)
