"""Leitura de contratos e Termos de Referência em PDF, por regra.

Tudo aqui é determinístico (regex): a IA não entra nesta etapa.
Antes de qualquer trecho sair do servidor, o texto é mascarado
(CPF, e-mail, telefone, matrícula) e o bloco de assinaturas é cortado.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from datetime import date, datetime

import pymupdf

# ---------------------------------------------------------------- texto ---

def texto_do_pdf(conteudo: bytes, progresso=None) -> str:
    doc = pymupdf.open(stream=conteudo, filetype="pdf")
    partes = []
    for i, pagina in enumerate(doc):
        partes.append(pagina.get_text())
        if progresso:
            progresso(i + 1, doc.page_count)
    return "\n".join(partes)


def remover_cabecalhos(texto: str, minimo: int = 5) -> str:
    """Tira linhas que se repetem em muitas páginas (cabeçalho e rodapé)."""
    linhas = texto.splitlines()
    contagem: dict[str, int] = {}
    for linha in linhas:
        k = linha.strip()
        if 8 <= len(k) <= 200:
            contagem[k] = contagem.get(k, 0) + 1
    repetidas = {k for k, n in contagem.items() if n >= minimo}
    pagina = re.compile(r"\s*(P[áa]g(?:ina|\.)\s*\d+\s*de\s*\d+|\(\w{3,6}\s*-\s*\w{2,6}\)\s*$|\d{1,5}\s*$)", re.I)
    return "\n".join(l for l in linhas if l.strip() not in repetidas and not pagina.match(l))


def normalizar(texto: str) -> str:
    texto = remover_cabecalhos(texto).replace("\u00a0", " ")
    texto = re.sub(r"-\n(?=[a-zà-ú])", "", texto)       # palavras hifenizadas na quebra
    texto = re.sub(r"\s+", " ", texto)
    return re.sub(r"(\d) ?/ ?(\d)", r"\1/\2", texto).strip()


_CPF = re.compile(r"\b\d{3}\.(?:\d{3}|X{3}|\*{3})\.\d{3}-(?:\d{2}|X{2}|\*{2})\b", re.I)
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_FONE = re.compile(r"\(?\b\d{2}\)?\s?\d{4,5}\s?-\s?\d{4}\b")
_MATRICULA = re.compile(r"\b\d{3}\.?\d{3}-\d{1,2}-\d{2}\b")


def mascarar(texto: str) -> str:
    corte = re.search(r"Assinaturas do documento", texto, re.I)
    if corte:
        texto = texto[: corte.start()]
    texto = _CPF.sub("***", texto)
    texto = _EMAIL.sub("***@***", texto)
    texto = _MATRICULA.sub("***", texto)
    texto = _FONE.sub("(**) ****-****", texto)
    return texto

# ------------------------------------------------------------- utilidades ---

def valor_br(s: str | None) -> float | None:
    if not s:
        return None
    try:
        return float(s.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def data_br(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%d/%m/%Y").date()
    except ValueError:
        return None


def somar_meses(d: date, meses: int) -> date:
    m = d.month - 1 + meses
    ano, mes = d.year + m // 12, m % 12 + 1
    dias = [31, 29 if ano % 4 == 0 and (ano % 100 or ano % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    return date(ano, mes, min(d.day, dias[mes - 1]))


_EXTENSO = {"doze": 12, "dezoito": 18, "vinte e quatro": 24, "vinte quatro": 24, "trinta e seis": 36,
            "quarenta e oito": 48, "sessenta": 60, "seis": 6, "três": 3, "tres": 3}

# --------------------------------------------------------------- extração ---

@dataclass
class Extracao:
    tipo: str = "Documento"
    numero: str | None = None
    processo: str | None = None
    cnpj_contratada: str | None = None
    contratada: str | None = None
    objeto: str | None = None
    preco_mensal: float | None = None
    valor_total: float | None = None
    valor_estimado: float | None = None
    vigencia_meses: int | None = None
    conta_da_publicacao: bool = False
    inicio: str | None = None
    fim: str | None = None
    prorrogavel_ate_anos: int | None = None
    trechos_prorrogacao: list[str] = field(default_factory=list)
    trechos_vigencia: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    paginas: int | None = None

    def dict(self):
        return asdict(self)


def _primeiro(padroes, texto, grupo=1, flags=re.I):
    for p in padroes:
        m = re.search(p, texto, flags)
        if m:
            return m.group(grupo)
    return None


def _frases_com(texto: str, termos: list[str], limite: int = 3, tamanho: int = 420) -> list[str]:
    frases = re.split(r"(?<=[.;])\s+(?=[A-Z0-9ÀÁÂÃÉÊÍÓÔÕÚÇ])", texto)
    achadas, vistas = [], set()
    for f in frases:
        fl = f.lower()
        if any(t in fl for t in termos):
            chave = fl[:80]
            if chave in vistas:
                continue
            vistas.add(chave)
            achadas.append(f[:tamanho].strip() + ("…" if len(f) > tamanho else ""))
            if len(achadas) >= limite:
                break
    return achadas


def extrair(texto_bruto: str) -> Extracao:
    t = mascarar(normalizar(texto_bruto))
    e = Extracao()

    eh_tr = bool(re.search(r"TERMO DE REFER[ÊE]NCIA", t[:3000], re.I))
    eh_contrato = bool(re.search(r"CONTRATANTE\s*:", t[:6000])) and bool(re.search(r"CONTRATADA\s*:", t[:8000]))
    e.tipo = "Contrato" if eh_contrato else ("Termo de Referência" if eh_tr else "Documento")

    e.numero = _primeiro([r"Contrato\s*n[ºo°.]*\s*(\d{1,5}/\d{4})", r"\b(\d{4}CT\d{6})\b", r"CT-\d{3,6}/\d{4}[\w/-]*"], t)
    e.processo = _primeiro([r"Processo\s+(?:SES\s*)?n?[ºo°]?\s*(?:SES\s*)?(\d{4,8}/\d{4})", r"\bSES\s+(\d{5}/\d{4})"], t)

    m = re.search(r"CONTRATADA\s*:\s*(.{3,120}?)\s+CNPJ\s*:?\s*(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})", t)
    if m:
        e.contratada, e.cnpj_contratada = m.group(1).strip(), m.group(2)
    else:
        cnpjs = re.findall(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", t)
        if len(cnpjs) >= 2:
            e.cnpj_contratada = cnpjs[1]

    e.objeto = _primeiro([
        r"Constitui objeto (?:do presente|deste) Contrato (?:a )?(.{20,500}?)(?:, conforme|\. )",
        r"\bOBJETO\b\s*(?:DO CONTRATO)?\s*1\.1\.?\s*(.{20,500}?)\. ",
        r"1\.\s*OBJETO\s+(.{20,500}?)\. ",
    ], t)

    e.preco_mensal = valor_br(_primeiro([
        r"pre[çc]o total mensal.{0,250}?ser[áa] de R\$\s*([\d.]+,\d{2})",
        r"(?:custo|valor) (?:estimado )?mensal (?:da contrata[çc][ãa]o )?[ée] de R\$\s*([\d.]+,\d{2})",
    ], t))
    e.valor_estimado = valor_br(_primeiro([
        r"perfazendo um total de R\$\s*([\d.]+,\d{2})",
        r"valor (?:total )?estimado.{0,120}?R\$\s*([\d.]+,\d{2})",
    ], t)) if e.tipo != "Contrato" else None
    e.valor_total = valor_br(_primeiro([
        r"valor (?:global|total) (?:do contrato|da contrata[çc][ãa]o)?\s*(?:[ée] de|:)?\s*R\$\s*([\d.]+,\d{2})",
    ], t))

    meses = _primeiro([r"prazo de vig[êe]ncia (?:da contrata[çc][ãa]o|do contrato)? ?[ée] de (\d{1,3})",
                       r"vig[êe]ncia.{0,80}?(\d{1,3})\s*\([^)]{3,30}\)\s*meses"], t)
    if not meses:
        ext = _primeiro([r"vig[êe]ncia.{0,80}?\b(" + "|".join(_EXTENSO) + r")\b\s*meses"], t)
        meses = _EXTENSO.get((ext or "").lower())
    e.vigencia_meses = int(meses) if meses else None
    if e.preco_mensal and e.vigencia_meses and not e.valor_total:
        e.valor_total = round(e.preco_mensal * e.vigencia_meses, 2)

    e.conta_da_publicacao = bool(re.search(r"contad[oa]s?\s+(?:a partir\s+)?da\s+publica[çc][ãa]o", t, re.I))
    faixa = re.search(r"vig[êe]ncia.{0,160}?(\d{2}/\d{2}/\d{4})\s*(?:a|até|ate)\s*(\d{2}/\d{2}/\d{4})", t, re.I)
    if faixa:
        e.inicio, e.fim = faixa.group(1), faixa.group(2)
    else:
        fim = _primeiro([r"(?:t[ée]rmino|fim|final) da vig[êe]ncia[^0-9]{0,40}(\d{2}/\d{2}/\d{4})",
                         r"vig[êe]ncia (?:at[ée]|ate) (\d{2}/\d{2}/\d{4})"], t)
        e.fim = fim

    anos = _primeiro([r"prorrog[áa]vel por at[ée] (\d{1,2}) anos", r"at[ée] o prazo (?:m[áa]ximo )?de (\d{1,2}) anos"], t)
    e.prorrogavel_ate_anos = int(anos) if anos else None
    e.trechos_vigencia = _frases_com(t, ["prazo de vigência", "prazo de vigencia"], limite=2)
    e.trechos_prorrogacao = _frases_com(t, ["prorrogável", "prorrogavel", "interesse ou desinteresse na prorrogação",
                                            "manifestar por escrito", "180 dias de antecedência", "180 (cento e oitenta) dias"], limite=4)

    if e.conta_da_publicacao and not e.fim:
        e.avisos.append("A vigência conta da publicação no DOE e a data não está no PDF: informe a data de publicação.")
    if e.tipo == "Termo de Referência":
        e.avisos.append("Termo de Referência traz valores estimados, não o preço contratado.")
    return e


def calcular_fim(e: Extracao, publicacao: date | None) -> date | None:
    if e.fim:
        return data_br(e.fim)
    if publicacao and e.vigencia_meses:
        return somar_meses(publicacao, e.vigencia_meses)
    return None


def trechos_para_ia(texto_bruto: str, limite: int = 15000) -> str:
    """Só as cláusulas que importam, já mascaradas, para mandar à LLM."""
    t = mascarar(normalizar(texto_bruto))
    blocos = []
    for termo in [r"CL[ÁA]USULA PRIMEIRA", r"DO OBJETO", r"pre[çc]o total mensal", r"VIG[ÊE]NCIA",
                  r"manifesta[çc][ãa]o de interesse", r"VALOR ESTIMADO",
                  r"180 (?:\(cento e oitenta\) )?dias"]:
        for m in list(re.finditer(termo, t, re.I))[:2]:
            blocos.append(t[max(0, m.start() - 150): m.start() + 1400])
    texto = "\n…\n".join(dict.fromkeys(blocos))
    return texto[:limite]
