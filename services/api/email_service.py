import logging

import httpx

from config import RESEND_API_KEY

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

    payload = {
        "from": SENDER,
        "to": [to_email],
        "subject": "Restablece tu contraseña",
        "html": (
            "<p>Haz clic en el siguiente enlace para restablecer tu contraseña:</p>"
            f"<p><a href='{reset_link}'>{reset_link}</a></p>"
            "<p>Este enlace expira en 30 minutos. Si no solicitaste este cambio, "
            "ignora este mensaje.</p>"
        ),
    }

    try:
        with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
            response = client.post(
                RESEND_URL,
                json=payload,
                headers={
                    "Authorization": f"Bearer {RESEND_API_KEY}",
                },
            )
        if response.status_code == 200:
            logger.info(
                "Email de reseteo enviado correctamente a %s", to_email)
            return True

        logger.warning(
            "Resend respondió %s al enviar email a %s. Link: %s",
            response.status_code,
            to_email,
            reset_link,
        )
        return False

    except httpx.TimeoutException:
        logger.warning(
            "Timeout al enviar email a %s (10s). Link: %s",
            to_email,
            reset_link,
        )
        return False
    except httpx.RequestError as exc:
        logger.warning(
            "Error de conexión al enviar email a %s: %s. Link: %s",
            to_email,
            exc,
            reset_link,
        )
        return False
    except Exception as exc:
        logger.warning(
            "Error inesperado al enviar email a %s: %s. Link: %s",
            to_email,
            exc,
            reset_link,
        )
        return False
