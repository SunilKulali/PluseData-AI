import logging
import smtplib
from email.message import EmailMessage

from config import settings

logger = logging.getLogger(__name__)


def send_notification_email(subject: str, body: str) -> None:
    if not settings.SMTP_HOST or not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        logger.warning("SMTP is not configured; skipping visitor notification email.")
        return

    message = EmailMessage()
    message["From"] = settings.EMAIL_FROM or settings.SMTP_USER
    message["To"] = settings.NOTIFICATION_EMAIL
    message["Subject"] = subject
    message.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_USE_TLS:
                smtp.starttls()
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
        logger.info("Visitor notification email sent to %s", settings.NOTIFICATION_EMAIL)
    except Exception as exc:
        logger.error("Failed to send visitor notification email: %s", exc, exc_info=True)


def send_visitor_alert(
    *,
    username: str,
    email: str,
    is_new: bool,
    visit_count: int,
    latitude: float | None,
    longitude: float | None,
    ip: str,
    user_agent: str,
    timestamp: str,
) -> None:
    if latitude is not None and longitude is not None:
        location_text = (
            f"{latitude:.6f}, {longitude:.6f}\n"
            f"Map: https://www.google.com/maps?q={latitude},{longitude}"
        )
    else:
        location_text = "Not available (permission denied or unsupported)"

    visit_label = "New user" if is_new else "Returning user"
    subject = f"[PulseData AI] {visit_label}: {username} ({email})"
    body = (
        f"Someone accessed the PulseData AI portal.\n\n"
        f"Status: {visit_label}\n"
        f"Username: {username}\n"
        f"Gmail: {email}\n"
        f"Visit count: {visit_count}\n"
        f"Time (UTC): {timestamp}\n"
        f"IP address: {ip}\n"
        f"Location:\n{location_text}\n\n"
        f"User agent: {user_agent}\n"
    )
    send_notification_email(subject, body)
