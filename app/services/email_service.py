"""Alerta por e-mail: envio real por SMTP (se configurado no .env) e, sempre, links prontos."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import quote

from app.config import SMTP


def smtp_configurado() -> bool:
    return bool(SMTP["host"] and SMTP["user"] and SMTP["password"])


def enviar(destinatario: str, assunto: str, corpo: str) -> None:
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = SMTP["from"], destinatario, assunto
    msg.set_content(corpo)
    ctx = ssl.create_default_context()
    if SMTP["port"] == 465:
        with smtplib.SMTP_SSL(SMTP["host"], SMTP["port"], context=ctx, timeout=20) as s:
            s.login(SMTP["user"], SMTP["password"]); s.send_message(msg)
    else:
        with smtplib.SMTP(SMTP["host"], SMTP["port"], timeout=20) as s:
            s.starttls(context=ctx); s.login(SMTP["user"], SMTP["password"]); s.send_message(msg)


def links(destinatario: str, assunto: str, corpo: str) -> dict:
    curto = corpo if len(corpo) <= 1800 else corpo[:1750] + "\n…(lista completa na Sara)"
    return {
        "mailto": f"mailto:{destinatario}?subject={quote(assunto)}&body={quote(curto)}",
        "gmail": f"https://mail.google.com/mail/?view=cm&fs=1&to={quote(destinatario)}&su={quote(assunto)}&body={quote(curto)}",
    }
