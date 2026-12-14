"""Portal de Dados Abertos de SC (CKAN): metadados ao vivo e leitura do arquivo de contratos."""
from __future__ import annotations

import csv
import io
import json

import httpx

from app.config import DATASET_SC

API = "https://dados.sc.gov.br/api/3/action/package_show"


async def metadados() -> dict:
    async with httpx.AsyncClient(timeout=10) as cli:
        r = await cli.get(API, params={"id": DATASET_SC})
        r.raise_for_status()
        res = r.json()["result"]
    recursos = [{"nome": x.get("name"), "formato": x.get("format"), "atualizado": x.get("last_modified") or x.get("metadata_modified"),
                 "url": x.get("url"), "tamanho": x.get("size")} for x in res.get("resources", [])]
    return {"titulo": res.get("title"), "atualizado": res.get("metadata_modified"),
            "pagina": f"https://dados.sc.gov.br/dataset/{DATASET_SC}", "recursos": recursos}


def ler_arquivo(nome: str, conteudo: bytes) -> list[dict]:
    """Aceita o JSON ou o CSV publicado no portal (ou um recorte dele)."""
    if nome.lower().endswith(".json"):
        dados = json.loads(conteudo.decode("utf-8-sig"))
        if isinstance(dados, dict):
            dados = dados.get("data") or dados.get("records") or dados.get("contratos") or []
        return dados
    texto = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texto = conteudo.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    amostra = texto[:5000]
    delim = ";" if amostra.count(";") > amostra.count(",") else ","
    return list(csv.DictReader(io.StringIO(texto), delimiter=delim))
