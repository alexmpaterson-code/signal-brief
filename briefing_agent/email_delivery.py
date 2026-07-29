from __future__ import annotations

import hashlib
import json
import os
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formatdate

import requests

from .models import RenderedBriefing


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    provider: str
    message_id: str
    duplicate_prevented: bool = False


def _idempotency_key(rendered: RenderedBriefing, recipients: tuple[str, ...]) -> str:
    recipient_hash = hashlib.sha256(
        ",".join(sorted(recipients)).encode("utf-8")
    ).hexdigest()[:12]
    day = rendered.generated_at.strftime("%Y-%m-%d")
    return f"signal-brief/{recipient_hash}/{day}"


def send_resend(
    rendered: RenderedBriefing,
    *,
    sender: str,
    recipients: tuple[str, ...],
) -> DeliveryResult:
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        raise RuntimeError("RESEND_API_KEY is required when EMAIL_PROVIDER=resend.")
    key = _idempotency_key(rendered, recipients)
    response = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Idempotency-Key": key,
        },
        data=json.dumps(
            {
                "from": sender,
                "to": list(recipients),
                "subject": rendered.subject,
                "html": rendered.html,
                "text": rendered.text,
                "tags": [
                    {"name": "type", "value": "daily-brief"},
                    {
                        "name": "edition",
                        "value": rendered.generated_at.strftime("%Y-%m-%d"),
                    },
                ],
            }
        ),
        timeout=(5, 30),
    )
    if response.status_code == 409:
        try:
            error_type = response.json().get("name") or response.json().get(
                "error", {}
            ).get("name")
        except ValueError:
            error_type = None
        if error_type in {
            "invalid_idempotent_request",
            "concurrent_idempotent_requests",
        }:
            return DeliveryResult(
                provider="resend",
                message_id=key,
                duplicate_prevented=True,
            )
    response.raise_for_status()
    payload = response.json()
    return DeliveryResult(provider="resend", message_id=str(payload["id"]))


def send_smtp(
    rendered: RenderedBriefing,
    *,
    sender: str,
    recipients: tuple[str, ...],
) -> DeliveryResult:
    host = os.getenv("SMTP_HOST")
    if not host:
        raise RuntimeError("SMTP_HOST is required when EMAIL_PROVIDER=smtp.")
    port = int(os.getenv("SMTP_PORT") or "465")
    username = os.getenv("SMTP_USERNAME")
    password = os.getenv("SMTP_PASSWORD")
    use_ssl = (os.getenv("SMTP_USE_SSL") or "true").lower() in {
        "1",
        "true",
        "yes",
    }
    use_starttls = (os.getenv("SMTP_USE_STARTTLS") or "false").lower() in {
        "1",
        "true",
        "yes",
    }

    message = EmailMessage()
    message["From"] = sender
    message["To"] = ", ".join(recipients)
    message["Subject"] = rendered.subject
    message["Date"] = formatdate(localtime=False)
    message["X-Entity-Ref-ID"] = _idempotency_key(rendered, recipients)
    if host.casefold().endswith("resend.com"):
        message["Resend-Idempotency-Key"] = _idempotency_key(
            rendered, recipients
        )
    message.set_content(rendered.text)
    message.add_alternative(rendered.html, subtype="html")

    smtp_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with smtp_class(host, port, timeout=30) as smtp:
        if use_starttls and not use_ssl:
            smtp.starttls()
        if username:
            smtp.login(username, password or "")
        smtp.send_message(message, to_addrs=list(recipients))
    return DeliveryResult(
        provider="smtp",
        message_id=str(message["X-Entity-Ref-ID"]),
    )


def deliver(
    rendered: RenderedBriefing,
    *,
    provider: str,
    sender: str,
    recipients: tuple[str, ...],
) -> DeliveryResult:
    if not recipients:
        raise RuntimeError("EMAIL_TO must contain at least one recipient.")
    if provider == "resend":
        return send_resend(rendered, sender=sender, recipients=recipients)
    if provider == "smtp":
        return send_smtp(rendered, sender=sender, recipients=recipients)
    raise ValueError("EMAIL_PROVIDER must be either 'resend' or 'smtp'.")
