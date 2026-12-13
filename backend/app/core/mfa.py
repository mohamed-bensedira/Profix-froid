"""Authentification à deux facteurs TOTP (RFC 6238), compatible Google Authenticator / FreeOTP."""
from __future__ import annotations

import io
import time

import pyotp
import segno

from app.core.config import settings


def new_secret() -> str:
    return pyotp.random_base32()


def provisioning_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=settings.mfa_issuer)


def qr_svg(uri: str) -> str:
    buffer = io.BytesIO()
    segno.make(uri, error="m").save(buffer, kind="svg", scale=5, border=2, xmldecl=False, svgns=True)
    return buffer.getvalue().decode("utf-8")


def verify_code(secret: str, code: str, last_step: int | None = None) -> int | None:
    """Retourne le pas TOTP accepté (anti-rejeu) ou None si le code est invalide ou déjà utilisé."""
    code = (code or "").strip().replace(" ", "")
    if not (code.isdigit() and len(code) == 6):
        return None
    totp = pyotp.TOTP(secret)
    now_step = int(time.time()) // 30
    for step in (now_step - 1, now_step, now_step + 1):
        if last_step is not None and step <= last_step:
            continue
        if totp.at(step * 30) == code:
            return step
    return None
