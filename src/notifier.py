"""Telegram and Discord notification dispatcher."""

from __future__ import annotations

from typing import Optional
import requests


def send_telegram(
    token: str,
    chat_id: str,
    message: str,
    timeout: int = 15,
) -> bool:
    if not token or not chat_id:
        return False
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = requests.post(
        url,
        json={
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": False,
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return True


def send_discord(
    webhook_url: str,
    message: str,
    timeout: int = 15,
) -> bool:
    if not webhook_url:
        return False
    resp = requests.post(
        webhook_url,
        json={"content": message},
        timeout=timeout,
    )
    resp.raise_for_status()
    return True


def broadcast(
    message_html: str,
    message_md: str,
    telegram_token: Optional[str] = None,
    telegram_chat_id: Optional[str] = None,
    discord_webhook: Optional[str] = None,
) -> bool:
    sent_any = False
    if bool(telegram_token) != bool(telegram_chat_id):
        print("[WARN] Incomplete Telegram config: both token and chat ID are required")
    elif telegram_token and telegram_chat_id:
        try:
            send_telegram(telegram_token, telegram_chat_id, message_html)
            sent_any = True
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            print(f"[WARN] Telegram send failed ({type(exc).__name__}, status={status})")

    if discord_webhook:
        try:
            send_discord(discord_webhook, message_md)
            sent_any = True
        except requests.RequestException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            print(f"[WARN] Discord send failed ({type(exc).__name__}, status={status})")

    if not sent_any:
        print("[INFO] No notification channel delivered. Console output:")
        print(message_md)

    return sent_any
