"""Parecer e triagem por LLM (opcional). Sem chave de API, a Sara segue só com regras."""
from __future__ import annotations

import json
import re

import httpx

from app.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL

BASE_LEGAL = """Use somente estas normas:
- Lei 14.133/2021, art. 107: contratos de serviços e fornecimentos contínuos podem ser prorrogados sucessivamente até 10 anos, se houver previsão no edital e as condições e preços continuarem vantajosos.
- Lei 14.133/2021, art. 75, VIII: contratação emergencial; não pode ser prorrogada; prevê apuração de responsabilidade de quem deu causa à emergência.
- IN SEA/SC nº 7/2026, art. 6º, §2º: o procedimento de prorrogação de contratos de serviços deve começar com antecedência mínima de 180 dias do fim da vigência."""


def disponivel() -> bool:
    return bool(ANTHROPIC_API_KEY)


async def _perguntar(prompt: str, max_tokens: int = 1400) -> str:
    async with httpx.AsyncClient(timeout=90) as cli:
        r = await cli.post("https://api.anthropic.com/v1/messages",
                           headers={"x-api-key": ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                           json={"model": ANTHROPIC_MODEL, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))


def _json(texto: str) -> dict:
    m = re.search(r"\{.*\}", texto, re.S)
    try:
        return json.loads(m.group(0)) if m else {"resumo": texto}
    except json.JSONDecodeError:
        return {"resumo": texto}


async def parecer(trechos: str, campos: dict, dias: int | None) -> dict:
    prompt = f"""Você apoia o gestor de contratos de uma unidade pública de saúde de Santa Catarina.
Leia os trechos do documento e os campos extraídos por regra. Não invente nada que não esteja neles ou na base legal.
Nunca cite nomes de pessoas.
{BASE_LEGAL}

Campos extraídos por regra: {json.dumps(campos, ensure_ascii=False, default=str)}
Dias até o fim da vigência: {dias if dias is not None else 'desconhecido'}

Trechos do documento:
\"\"\"{trechos}\"\"\"

Responda só com JSON: {{"resumo": "3 linhas", "acao": "o que o gestor deve fazer e até quando", "riscos": ["..."], "checklist": ["5 itens"], "base_legal": ["artigos usados"]}}"""
    return _json(await _perguntar(prompt))


async def triagem(objeto: str, dias: int | None) -> dict:
    prompt = f"""{BASE_LEGAL}
Objeto de um contrato da Saúde de SC: \"{objeto}\". Dias até vencer: {dias}.
Responda só com JSON: {{"criticidade": "Alta|Média|Baixa", "justificativa": "1 frase baseada no objeto", "risco_se_vencer": "1 frase", "acao": "1 frase realista para o prazo"}}.
Alta = afeta o paciente diretamente (UTI, emergência, centro cirúrgico, exames, alimentação de pacientes)."""
    return _json(await _perguntar(prompt, 500))
