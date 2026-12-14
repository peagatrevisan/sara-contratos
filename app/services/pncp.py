"""Consulta de contratos na API pública do PNCP (pncp.gov.br/api/consulta)."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

import httpx

BASE = "https://pncp.gov.br/api/consulta/v1/contratos"


async def buscar_contratos(cnpj: str, desde: date, ate: date, log=print, max_paginas: int = 40) -> list[dict]:
    """Busca por janelas de até 365 dias (data de publicação), paginando e respeitando o limite de requisições."""
    registros: list[dict] = []
    async with httpx.AsyncClient(timeout=30, headers={"Accept": "application/json"}) as cli:
        ini = desde
        while ini <= ate:
            fim = min(ini + timedelta(days=364), ate)
            pagina = 1
            while pagina <= max_paginas:
                params = {"dataInicial": ini.strftime("%Y%m%d"), "dataFinal": fim.strftime("%Y%m%d"),
                          "cnpjOrgao": cnpj, "pagina": pagina, "tamanhoPagina": 500}
                for tentativa in range(5):
                    r = await cli.get(BASE, params=params)
                    if r.status_code == 429:
                        espera = 2 ** tentativa
                        log(f"PNCP pediu para esperar (429); nova tentativa em {espera}s")
                        await asyncio.sleep(espera)
                        continue
                    break
                if r.status_code == 204 or not r.content:
                    break
                r.raise_for_status()
                js = r.json()
                dados = js.get("data", js if isinstance(js, list) else [])
                registros.extend(dados)
                total_pag = js.get("totalPaginas") or 1
                log(f"{ini:%d/%m/%Y}–{fim:%d/%m/%Y}: página {pagina}/{total_pag}, {len(dados)} contratos")
                if pagina >= total_pag or not dados:
                    break
                pagina += 1
                await asyncio.sleep(0.4)
            ini = fim + timedelta(days=1)
    return registros
