import json
import smtplib
from email.message import EmailMessage
from datetime import datetime, timezone
from app.core.config import BASE_DIR, get_settings


def send_password_reset_email(recipient_email: str, reset_token: str) -> dict:
    """
    Sends a password reset email if SMTP is configured; otherwise writes to a local
    development outbox directory and honestly reports that external email was not sent.
    """
    settings = get_settings()
    if settings.SMTP_HOST:
        msg = EmailMessage()
        msg["Subject"] = "FindBack AI Password Reset"
        msg["From"] = settings.SMTP_FROM
        msg["To"] = recipient_email
        msg.set_content(
            f"Use this one-time password reset token within 30 minutes:\n\n{reset_token}\n\n"
            "If you did not request this, ignore this message."
        )
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return {"email_sent": True, "delivery": "smtp"}

    # Local dev mail-catcher outbox (never claim SMTP sent when unconfigured)
    outbox_dir = BASE_DIR / "tmp_outbox"
    outbox_dir.mkdir(parents=True, exist_ok=True)
    record = {
        "to": recipient_email,
        "subject": "FindBack AI Password Reset",
        "token": reset_token,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    out_file = outbox_dir / f"reset_{int(datetime.now(timezone.utc).timestamp())}.json"
    out_file.write_text(json.dumps(record, indent=2), encoding="utf-8")
    return {"email_sent": False, "delivery": "local_dev_outbox", "outbox_file": str(out_file)}
