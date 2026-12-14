import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "data"
WEB = RAIZ / "web"


def _carregar_env():
    arq = RAIZ / ".env"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if linha and not linha.startswith("#") and "=" in linha:
                k, v = linha.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_carregar_env()

EMAIL_PADRAO = os.getenv("EMAIL_GESTOR", "")
SMTP = {
    "host": os.getenv("SMTP_HOST", ""),
    "port": int(os.getenv("SMTP_PORT", "587")),
    "user": os.getenv("SMTP_USER", ""),
    "password": os.getenv("SMTP_PASSWORD", ""),
    "from": os.getenv("SMTP_FROM", os.getenv("SMTP_USER", "")),
}
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5-5")
CNPJ_FES = os.getenv("CNPJ_ORGAO", "80673411000187")  # Fundo Estadual de Saúde de SC
UNIDADE_PADRAO = os.getenv("FILTRO_UNIDADE", "Fundo Estadual de Saúde")
DATASET_SC = "93dab950-e805-4388-8418-cfb3b73f1623"
