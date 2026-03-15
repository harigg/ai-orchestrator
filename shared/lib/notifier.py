"""Notification client — Slack and WhatsApp (via Twilio)."""
import asyncio
import logging
import os

import httpx

logger = logging.getLogger(__name__)

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_WHATSAPP_FROM = os.getenv("TWILIO_WHATSAPP_FROM", "")
WHATSAPP_TO = os.getenv("WHATSAPP_TO", "")


async def notify_slack(message: str) -> bool:
    if not SLACK_WEBHOOK_URL:
        logger.warning("SLACK_WEBHOOK_URL not set — skipping Slack")
        return False
    async with httpx.AsyncClient() as client:
        r = await client.post(
            SLACK_WEBHOOK_URL,
            json={"text": message, "username": "AI Orchestrator", "icon_emoji": ":robot_face:"},
            timeout=10,
        )
        ok = r.status_code == 200
        if not ok:
            logger.error(f"Slack failed: {r.status_code}")
        return ok


async def notify_whatsapp(message: str) -> bool:
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM, WHATSAPP_TO]):
        logger.warning("Twilio credentials incomplete — skipping WhatsApp")
        return False
    url = f"https://api.twilio.com/2010-04-01/Accounts/{TWILIO_ACCOUNT_SID}/Messages.json"
    async with httpx.AsyncClient() as client:
        r = await client.post(
            url,
            auth=(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN),
            data={"From": TWILIO_WHATSAPP_FROM, "To": WHATSAPP_TO, "Body": message},
            timeout=10,
        )
        ok = r.status_code in (200, 201)
        if not ok:
            logger.error(f"WhatsApp failed: {r.status_code}")
        return ok


async def notify_all(message: str) -> None:
    await asyncio.gather(
        notify_slack(message),
        notify_whatsapp(message),
        return_exceptions=True,
    )
