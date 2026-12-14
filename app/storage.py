"""Armazenamento simples em arquivos JSON na pasta data/ (suficiente para o piloto)."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from app.config import DADOS

DADOS.mkdir(exist_ok=True)


def _serial(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def salvar(nome: str, dados) -> None:
    (DADOS / nome).write_text(json.dumps(dados, ensure_ascii=False, default=_serial), encoding="utf-8")


def carregar(nome: str, padrao=None):
    arq: Path = DADOS / nome
    if not arq.exists():
        return padrao
    return json.loads(arq.read_text(encoding="utf-8"))
