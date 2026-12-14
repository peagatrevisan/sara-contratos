"""SARA (Saúde: Alerta de Renovação Antecipada) – servidor local (FastAPI).

Rodar:  python -m uvicorn app.main:app --port 8000   →   http://localhost:8000
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import storage
from app.config import CNPJ_FES, EMAIL_PADRAO, UNIDADE_PADRAO, WEB
from app.core import extracao, normaliza, regras
from app.services import dados_sc, email_service, llm, pncp

app = FastAPI(title="SARA – Saúde: Alerta de Renovação Antecipada", version="1.0")
_TEXTOS: dict[str, str] = {}          # texto bruto dos PDFs lidos nesta sessão (só em memória)
_LOG: list[str] = []


def _log(msg: str):
    _LOG.append(f"{datetime.now():%H:%M:%S} {msg}")
    del _LOG[:-200]


def _ref(ref: str | None) -> date:
    return date.fromisoformat(ref) if ref else date.today()


# ------------------------------------------------------------------ status ---
@app.get("/api/status")
def status():
    sc, pn = storage.carregar("base_sc.json", []), storage.carregar("base_pncp.json", [])
    meta = storage.carregar("meta.json", {})
    return {"hoje": date.today().isoformat(), "email_padrao": EMAIL_PADRAO, "smtp": email_service.smtp_configurado(),
            "llm": llm.disponivel(), "base_sc": len(sc), "base_pncp": len(pn), "meta": meta, "cnpj_padrao": CNPJ_FES,
            "unidade_padrao": UNIDADE_PADRAO}


@app.get("/api/log")
def log():
    return _LOG[-40:]


# ------------------------------------------------------------ fontes de dados ---
@app.get("/api/fontes/sc")
async def fontes_sc():
    try:
        return await dados_sc.metadados()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Portal dados.sc.gov.br indisponível agora ({e.__class__.__name__}).")


@app.post("/api/fontes/sc/arquivo")
async def subir_base_sc(arquivo: UploadFile = File(...), unidade: str = UNIDADE_PADRAO):
    brutos = dados_sc.ler_arquivo(arquivo.filename, await arquivo.read())
    filtro = (unidade or "").strip().lower()
    itens = [normaliza.de_dados_sc(r) for r in brutos if normaliza.eh_registro_sc(r)]
    if filtro:
        itens = [i for i in itens if filtro in i["unidade"].lower()]
    vistos, unicos = set(), []
    for i in itens:
        if i["id"] not in vistos and (i["valor"] or 0) > 0:
            vistos.add(i["id"]); unicos.append(i)
    storage.salvar("base_sc.json", unicos)
    meta = storage.carregar("meta.json", {}); meta["sc"] = {"arquivo": arquivo.filename, "carregado_em": datetime.now().isoformat(timespec="minutes"),
                                                             "unidade": unidade, "registros": len(unicos)}
    storage.salvar("meta.json", meta)
    return {"registros_lidos": len(brutos), "salvos": len(unicos)}


class SyncPNCP(BaseModel):
    cnpj: str = CNPJ_FES
    anos: int = 4


@app.post("/api/fontes/pncp/sincronizar")
async def sincronizar_pncp(p: SyncPNCP):
    ate = date.today(); desde = ate - timedelta(days=365 * p.anos)
    cnpj = "".join(ch for ch in p.cnpj if ch.isdigit())
    _log(f"Buscando contratos do CNPJ {cnpj} no PNCP desde {desde:%d/%m/%Y}")
    try:
        brutos = await pncp.buscar_contratos(cnpj, desde, ate, log=_log)
    except Exception as e:  # noqa: BLE001
        _log(f"Falha no PNCP: {e}")
        raise HTTPException(502, f"PNCP indisponível agora ({e.__class__.__name__}). Tente de novo em alguns minutos.")
    itens = {}
    for r in brutos:
        n = normaliza.de_pncp(r); itens[n["id"]] = n
    storage.salvar("base_pncp.json", list(itens.values()))
    meta = storage.carregar("meta.json", {}); meta["pncp"] = {"cnpj": cnpj, "desde": desde.isoformat(), "sincronizado_em": datetime.now().isoformat(timespec="minutes"),
                                                               "registros": len(itens)}
    storage.salvar("meta.json", meta)
    _log(f"PNCP: {len(itens)} contratos salvos")
    return {"contratos": len(itens)}


# --------------------------------------------------------------- painel ---
def _montar(ref: date, fonte: str) -> list[dict]:
    base = []
    if fonte in ("todas", "sc"):
        base += storage.carregar("base_sc.json", [])
    if fonte in ("todas", "pncp"):
        base += storage.carregar("base_pncp.json", [])
    saida = []
    for c in base:
        fim = normaliza.para_data(c.get("fim"))
        if not regras.eh_vigente(fim, c.get("situacao"), ref):
            continue
        d = regras.dias_ate(fim, ref)
        crit, por_que = regras.criticidade(c.get("objeto"))
        saida.append({**c, "dias": d, "faixa": regras.faixa(d), "criticidade": crit, "criticidade_motivo": por_que,
                      "categoria": regras.categoria(c.get("objeto")), "acao": regras.acao_sugerida(d)})
    vmax = max((c.get("valor") or 0 for c in saida), default=0)
    for c in saida:
        c["score"] = regras.score(c["dias"], c.get("valor"), c["criticidade"], vmax)
    return sorted(saida, key=lambda c: (c["dias"] if c["dias"] is not None else 10**6))


@app.get("/api/painel")
def painel(ref: str | None = None, fonte: str = "todas"):
    r = _ref(ref); itens = _montar(r, fonte); n = len(itens)
    def conta(lim): return sum(1 for c in itens if c["dias"] is not None and c["dias"] <= lim)
    cards = {"vigentes": n, **{f"ate_{l}": conta(l) for l in (30, 90, 120, 180)},
             "valor_120": round(sum(c.get("valor") or 0 for c in itens if c["dias"] is not None and c["dias"] <= 120), 2),
             "alta_30": sum(1 for c in itens if c["dias"] is not None and c["dias"] <= 30 and c["criticidade"] == "Alta")}
    return {"ref": r.isoformat(), "cards": cards, "contratos": itens, "enviados": storage.carregar("enviados.json", [])}


@app.post("/api/triagem")
async def triagem(c: dict):
    if not llm.disponivel():
        crit, por_que = regras.criticidade(c.get("objeto"))
        return {"fonte": "Regra", "criticidade": crit, "justificativa": por_que, "acao": regras.acao_sugerida(c.get("dias"))}
    try:
        return {"fonte": "LLM – revisar", **(await llm.triagem(c.get("objeto", ""), c.get("dias")))}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Falha na IA ({e.__class__.__name__}).")


# ---------------------------------------------------------------- PDF ---
@app.post("/api/pdf/ler")
async def ler_pdf(arquivo: UploadFile = File(...)):
    conteudo = await arquivo.read()
    try:
        doc = extracao.pymupdf.open(stream=conteudo, filetype="pdf")
        paginas = doc.page_count
        texto = "\n".join(p.get_text() for p in doc)
    except Exception:
        raise HTTPException(400, "Não consegui abrir o PDF.")
    if len(texto.strip()) < 200:
        raise HTTPException(422, "O PDF parece ser imagem escaneada (sem texto). Esta versão não faz OCR.")
    e = extracao.extrair(texto); e.paginas = paginas
    doc_id = uuid.uuid4().hex[:10]; _TEXTOS[doc_id] = texto
    return {"id": doc_id, "arquivo": arquivo.filename, **e.dict()}


class PedidoParecer(BaseModel):
    id: str
    campos: dict
    publicacao: str | None = None
    ref: str | None = None


def _fim(campos: dict, publicacao: str | None) -> date | None:
    e = extracao.Extracao(**{k: v for k, v in campos.items() if k in extracao.Extracao.__dataclass_fields__})
    return extracao.calcular_fim(e, date.fromisoformat(publicacao) if publicacao else None)


@app.post("/api/pdf/prazo")
def prazo(p: PedidoParecer):
    fim = _fim(p.campos, p.publicacao); r = _ref(p.ref); d = regras.dias_ate(fim, r)
    return {"fim": fim.isoformat() if fim else None, "dias": d, "faixa": regras.faixa(d), "acao": regras.acao_sugerida(d)}


@app.post("/api/pdf/parecer")
async def parecer(p: PedidoParecer):
    fim = _fim(p.campos, p.publicacao); d = regras.dias_ate(fim, _ref(p.ref))
    if llm.disponivel() and p.id in _TEXTOS:
        try:
            return {"fonte": "LLM ao vivo – revisar", **(await llm.parecer(extracao.trechos_para_ia(_TEXTOS[p.id]), p.campos, d))}
        except Exception as e:  # noqa: BLE001
            _log(f"IA falhou: {e}")
    return {"fonte": "Regra (sem IA)", **_parecer_regra(p.campos, d)}


def _brl(v): return "não identificado" if v is None else f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _parecer_regra(c: dict, dias: int | None) -> dict:
    obj = c.get("objeto") or "não identificado"
    if len(obj) > 220:
        obj = obj[:220].rsplit(" ", 1)[0].rstrip(",;( ") + "…"
    resumo = f"{c.get('tipo')} {c.get('numero') or ''}. Objeto: {obj}. "
    if c.get("preco_mensal"):
        resumo += f"Preço mensal {_brl(c['preco_mensal'])}; total no período {_brl(c.get('valor_total'))}. "
    if c.get("vigencia_meses"):
        resumo += f"Vigência de {c['vigencia_meses']} meses" + (" contados da publicação no DOE" if c.get("conta_da_publicacao") else "") + "."
    return {
        "resumo": resumo.strip(),
        "acao": regras.acao_sugerida(dias),
        "riscos": ["Se vencer sem renovação, o órgão pode ter de recorrer à contratação emergencial (Lei 14.133, art. 75, VIII), que não pode ser prorrogada."],
        "checklist": ["Confirmar a data de publicação no DOE e a data final da vigência",
                      "Verificar se o edital prevê prorrogação (Lei 14.133, art. 107)",
                      "Comunicar a contratada e registrar a manifestação de interesse no prazo da cláusula",
                      "Atestar vantajosidade de preço e condições antes de prorrogar",
                      "Se não houver prorrogação, iniciar nova licitação com 180 dias de antecedência (IN SEA/SC 7/2026)"],
        "base_legal": ["Lei 14.133/2021, arts. 75, VIII e 107", "IN SEA/SC nº 7/2026, art. 6º, §2º"],
    }


class NovoEnviado(BaseModel):
    campos: dict
    publicacao: str | None = None
    arquivo: str | None = None


@app.post("/api/enviados")
def adicionar(e: NovoEnviado):
    fim = _fim(e.campos, e.publicacao)
    lista = storage.carregar("enviados.json", [])
    item = {"id": uuid.uuid4().hex[:8], "numero": e.campos.get("numero"), "objeto": e.campos.get("objeto"),
            "fornecedor": normaliza.fornecedor_seguro(e.campos.get("contratada")), "valor": e.campos.get("valor_total") or e.campos.get("valor_estimado"),
            "preco_mensal": e.campos.get("preco_mensal"), "fim": fim.isoformat() if fim else None, "tipo": e.campos.get("tipo"),
            "arquivo": e.arquivo, "fonte": "Enviado pelo gestor", "adicionado_em": datetime.now().isoformat(timespec="minutes")}
    lista.append(item); storage.salvar("enviados.json", lista)
    return item


@app.delete("/api/enviados/{item_id}")
def remover(item_id: str):
    storage.salvar("enviados.json", [i for i in storage.carregar("enviados.json", []) if i["id"] != item_id])
    return {"ok": True}


# ---------------------------------------------------------------- alerta ---
class PedidoAlerta(BaseModel):
    destinatario: str = EMAIL_PADRAO
    limite_dias: int = 30
    ref: str | None = None
    fonte: str = "todas"
    ids: list[str] | None = None
    enviar: bool = False


@app.post("/api/alerta")
def alerta(p: PedidoAlerta):
    r = _ref(p.ref)
    itens = [c for c in _montar(r, p.fonte) if (p.ids and c["id"] in p.ids) or (not p.ids and c["dias"] is not None and c["dias"] <= p.limite_dias)]
    if not itens:
        raise HTTPException(404, "Nenhum contrato no filtro escolhido.")
    assunto = f"[SARA] {len(itens)} contrato(s) vencem em até {p.limite_dias} dias" if not p.ids else f"[SARA] Contrato {itens[0]['numero']} vence em {itens[0]['dias']} dias"
    linhas = [f"• {c['dias']} dias | {c['numero']} | {(c.get('objeto') or '')[:60]} | {_brl(c.get('valor'))} | Criticidade: {c['criticidade']}" for c in itens]
    corpo = (f"SARA – data de referência {r:%d/%m/%Y}\n\n" + "\n".join(linhas) +
             "\n\nAção: iniciar a renovação ou avaliar prorrogação (Lei 14.133, art. 107). Sem renovação, risco de contratação emergencial (art. 75, VIII)."
             "\nFontes: dados.sc.gov.br (Contratos) e PNCP.\nAlerta gerado pela Sara – revisar antes de agir.")
    enviado, erro = False, None
    if p.enviar:
        if not email_service.smtp_configurado():
            erro = "SMTP não configurado no .env: use os botões Outlook/Gmail."
        else:
            try:
                email_service.enviar(p.destinatario, assunto, corpo); enviado = True
            except Exception as e:  # noqa: BLE001
                erro = f"Falha no envio: {e.__class__.__name__}"
    return {"assunto": assunto, "corpo": corpo, "quantidade": len(itens), "enviado": enviado, "erro": erro,
            **email_service.links(p.destinatario, assunto, corpo)}


# ---------------------------------------------------------------- web ---
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.get("/")
def inicio():
    return FileResponse(WEB / "index.html")
