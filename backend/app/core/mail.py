"""Envoi d'e-mails : SMTP si configuré, sinon journalisation (développement)."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger("profix.mail")


def send_email(to: str, subject: str, body: str) -> bool:
    """Retourne True si le message a été remis au serveur SMTP."""
    if not settings.smtp_host:
        # Le corps contient parfois un lien à usage unique : ne jamais le journaliser en production.
        if settings.app_env == "production":
            logger.warning("SMTP non configuré : e-mail à %s non envoyé (%s)", to, subject)
        else:
            logger.info("E-mail (console) à %s — %s\n%s", to, subject, body)
        return False
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user:
                smtp.login(settings.smtp_user, settings.smtp_password)
            smtp.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception("Échec d'envoi SMTP à %s", to)
        return False
