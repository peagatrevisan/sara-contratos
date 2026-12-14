"""Converte registros do dados.sc.gov.br e do PNCP para um formato único."""
from __future__ import annotations

import re
from datetime import date, datetime

_EMPRESA = re.compile(r"\b(LTDA|S\.?/?A\.?|EIRELI|\bME\b|EPP|CIA|COMPANHIA|ASSOCIA|FUNDA[ÇC][ÃA]O|INSTITUTO|HOSPITAL|"
                      r"COOPERATIVA|SERVI[ÇC]OS|COM[ÉE]RCIO|IND[ÚU]STRIA|EMPRESA|SOCIEDADE|UNIVERSIDADE|MUNIC[ÍI]PIO|"
                      r"ESTADO|SECRETARIA|BANCO|CONS[ÓO]RCIO|CENTRO|CL[ÍI]NICA|LABORAT|TELECOM|ENERGIA|ENGENHARIA)", re.I)
PF = "Fornecedor pessoa física/individual (nome omitido)"


def fornecedor_seguro(nome: str | None, documento: str | None = None) -> str:
    doc = re.sub(r"\D", "", documento or "")
    if len(doc) == 11:
        return PF
    if not nome or nome.strip().lower() in {"pessoa física", "pessoa fisica"}:
        return PF if nome else "Não informado"
    return nome.strip() if _EMPRESA.search(nome) else PF


def para_data(v) -> date | None:
    if not v:
        return None
    s = str(v).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def para_num(v) -> float | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def de_dados_sc(r: dict) -> dict:
    return {
        "id": f"sc:{r.get('CDUNIDADEGESTORA','')}:{r.get('NUCONTRATO','')}",
        "numero": str(r.get("NUCONTRATO") or "").strip(),
        "objeto": (r.get("OBJETO") or r.get("RESUMO") or "").strip(),
        "fornecedor": fornecedor_seguro(r.get("CONTRATADO"), r.get("IDCONTRATADO")),
        "valor": para_num(r.get("VLATUAL")) or para_num(r.get("VLORIGINAL")),
        "inicio": para_data(r.get("DTINICIO")),
        "fim": para_data(r.get("DTFIMATUAL")) or para_data(r.get("DTFIM")),
        "situacao": (r.get("SITUACAO") or "").strip(),
        "unidade": (r.get("NMUNIDADEGESTORA") or "").strip(),
        "fonte": "dados.sc.gov.br",
    }


def de_pncp(r: dict) -> dict:
    unidade = (r.get("unidadeOrgao") or {}).get("nomeUnidade") or (r.get("orgaoEntidade") or {}).get("razaoSocial") or ""
    numero = r.get("numeroContratoEmpenho") or r.get("numeroControlePNCP") or ""
    ano = r.get("anoContrato")
    return {
        "id": f"pncp:{r.get('numeroControlePNCP') or numero}",
        "numero": f"{numero}/{ano}" if ano and "/" not in str(numero) else str(numero),
        "objeto": (r.get("objetoContrato") or "").strip(),
        "fornecedor": fornecedor_seguro(r.get("nomeRazaoSocialFornecedor"), r.get("niFornecedor")),
        "valor": para_num(r.get("valorGlobal")) or para_num(r.get("valorInicial")),
        "inicio": para_data(r.get("dataVigenciaInicio")),
        "fim": para_data(r.get("dataVigenciaFim")),
        "situacao": "",
        "unidade": unidade.strip(),
        "fonte": "PNCP",
        "link": link_pncp(r.get("numeroControlePNCP")),
    }


def link_pncp(controle: str | None) -> str | None:
    """'80673411000187-2-000123/2025' -> https://pncp.gov.br/app/contratos/80673411000187/2025/123"""
    m = re.match(r"(\d{14})-\d-(\d+)/(\d{4})", controle or "")
    return f"https://pncp.gov.br/app/contratos/{m.group(1)}/{m.group(3)}/{int(m.group(2))}" if m else None


def eh_registro_sc(r: dict) -> bool:
    return "NUCONTRATO" in r or "DTFIMATUAL" in r
