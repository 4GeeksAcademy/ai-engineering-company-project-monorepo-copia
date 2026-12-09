import logging

import httpx

from app.core.config import RESEND_API_KEY

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
SENDER = "onboarding@resend.dev"
TIMEOUT_SECONDS = 10


def send_reset_email(to_email: str, reset_link: str) -> bool:
    """Envía un email de reseteo de contraseña vía Resend.

    Retorna True si Resend respondió 200, False en cualquier otro caso
    (incluyendo errores de red, timeout, 4xx, 5xx o falta de API key).
    Nunca lanza excepción.
    """
    if not RESEND_API_KEY:
        logger.info(
            "⚠️  RESEND_API_KEY no configurada. Link de reseteo:\n"
            "    Email: %s\n"
            "    Link : %s",
            to_email,
            reset_link,
        )
        return False

    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            resp = client.post(
                RESEND_URL,
                headers={
                    "Authorization": f"Bearer {RESEND_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": SENDER,
                    "to": [to_email],
                    "subject": "Recuperación de contraseña - HealthCore",
                    "html": f'<p>Haz clic <a href="{reset_link}">aquí</a> para restablecer tu contraseña. Este enlace expira en 30 minutos.</p>',
                },
            )
            if resp.status_code == 200:
                logger.info("Email de reseteo enviado a %s", to_email)
                return True
            logger.warning("Resend respondió HTTP %s: %s",
                           resp.status_code, resp.text)
            return False
    except httpx.TimeoutException:
        logger.warning("Timeout al enviar email a %s", to_email)
        return False
    except httpx.RequestError as exc:
        logger.warning("Error de conexión con Resend: %s", exc)
        return False
