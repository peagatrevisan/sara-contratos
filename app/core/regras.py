"""Regras da Sara: vigência, faixas de prazo, criticidade e score.

Regra calcula, IA sugere, pessoa decide: nada aqui usa IA.
"""
from __future__ import annotations

import math
import re
import unicodedata
from datetime import date

SITUACOES_ENCERRADAS = {"encerrado", "concluído", "concluido", "vencido", "rescindido", "inativado"}
FAIXAS = [(30, "≤30 dias"), (90, "≤90 dias"), (120, "≤120 dias"), (180, "≤180 dias")]

_ALTA = ["uti", "emergência", "emergencia", "pronto-socorro", "pronto socorro", "centro cirúrgico", "cirurg",
         "ventilador", "respirador", "tomografia", "ressonância", "hemodiálise", "hemodialise", "oxigênio",
         "gases medicinais", "medicament", "nutrição enteral", "nutrição parenteral", "refeições", "alimentação de pacientes",
         "exames", "laborat", "radiolog", "transporte aéreo", "uti aérea", "home care", "banco de sangue", "hemoterapia",
         "esteriliza", "autoclave", "lavanderia hospitalar", "limpeza hospitalar", "área hospitalar", "diagnóstic",
         "molecular", "intra-aórtico", "contra-pulsação", "desfibrilador", "monitor multiparamétrico", "endoscop", "anestesia"]
_BAIXA = ["locação de imóvel", "locacao de imovel", "aluguel", "material de expediente", "escritório", "mobiliário",
          "jardinagem", "paisagismo", "copeira", "publicidade", "evento"]


def dias_ate(fim: date | None, ref: date) -> int | None:
    return (fim - ref).days if fim else None


def eh_vigente(fim: date | None, situacao: str | None, ref: date) -> bool:
    if not fim or fim < ref:
        return False
    return (situacao or "").strip().lower() not in SITUACOES_ENCERRADAS


def faixa(dias: int | None) -> str | None:
    if dias is None:
        return None
    for limite, rotulo in FAIXAS:
        if dias <= limite:
            return rotulo
    return ">180 dias"


def _sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def criticidade(objeto: str | None) -> tuple[str, str]:
    o = _sem_acento(objeto or "")
    for k in _ALTA:
        if _sem_acento(k) in o:
            return "Alta", f"o objeto cita “{k}”, ligado ao atendimento direto ao paciente"
    for k in _BAIXA:
        if _sem_acento(k) in o:
            return "Baixa", f"o objeto cita “{k}”, atividade de apoio administrativo"
    return "Média", "afeta o funcionamento da unidade, sem relação direta com o paciente identificada no objeto"


def categoria(objeto: str | None) -> str:
    o = (objeto or "").lower()
    if re.search(r"\b(obra|reforma|constru|ampliação|projeto|engenharia|subestação)", o):
        return "Obra ou projeto"
    if re.search(r"(manuten|limpeza|higieniza|vigilân|portaria|lavanderia|locação|laudos|exames|transporte|terceiriza|serviços)", o):
        return "Serviço contínuo"
    if re.search(r"(refeiç|alimenta|medicament|insumo|gases|oxigênio|nutrição enteral|nutrição parenteral)", o):
        return "Fornecimento contínuo"
    return "Outros (a classificar)"


def score(dias: int | None, valor: float | None, crit: str, valor_max: float) -> float:
    """0,5 × vencimento + 0,3 × valor + 0,2 × criticidade (pesos definidos pelo time, a calibrar no piloto)."""
    venc = 0.0 if dias is None else max(0.0, 1 - min(max(dias, 0), 180) / 180)
    val = 0.0 if not valor or valor_max <= 0 else math.log10(1 + valor) / math.log10(1 + valor_max)
    c = {"Alta": 1.0, "Média": 0.5, "Baixa": 0.0}.get(crit, 0.5)
    return round(0.5 * venc + 0.3 * val + 0.2 * c, 3)


def acao_sugerida(dias: int | None) -> str:
    if dias is None:
        return "Informar a data de fim da vigência para calcular o prazo."
    if dias <= 30:
        return "Prazo crítico: avaliar prorrogação imediata (se o contrato permitir, Lei 14.133 art. 107) e registrar justificativa."
    if dias <= 120:
        return "Iniciar já o processo de prorrogação ou nova contratação; a norma pedia início 180 dias antes."
    if dias <= 180:
        return "Dentro da janela da IN SEA/SC 7/2026: iniciar a prorrogação ou a nova licitação agora."
    return "Acompanhar: entra na janela de 180 dias em breve."
