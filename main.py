#!/usr/bin/env python3
"""Free Games Autopilot — Epic Games & Steam automated monitor and claimer."""

from __future__ import annotations

import argparse
import html
import os
import sys
from typing import List

from src.epic_monitor import EpicGame, fetch_epic_free_games
from src.notifier import broadcast
from src.state import StateStore
from src.steam_claimer import (
    SteamPromoGame,
    claim_steam_license,
    fetch_steam_free_to_keep,
)


def _format_epic_alert(new_games: List[EpicGame], upcoming: List[EpicGame]) -> tuple[str, str]:
    html_lines = ["🎮 <b>ألعاب مجانية جديدة على Epic Games Store!</b>", ""]
    md_lines = ["🎮 **ألعاب مجانية جديدة على Epic Games Store!**", ""]

    for g in new_games:
        safe_title = html.escape(g.title)
        html_lines.append(
            f"• <b>{safe_title}</b> (السعر الأصلي: {html.escape(g.original_price)})\n"
            f"  ⚡ <a href=\"{g.checkout_url}\">استلام فوري (1-Click Checkout)</a> | "
            f"<a href=\"{g.store_url}\">صفحة اللعبة</a>\n"
            f"  ⏳ متاحة حتى: <code>{g.end_date[:16].replace('T', ' ')} UTC</code>"
        )
        md_lines.append(
            f"- **{g.title}** (السعر الأصلي: {g.original_price})\n"
            f"  ⚡ استلام فوري: {g.checkout_url}\n"
            f"  🔗 صفحة اللعبة: {g.store_url}\n"
            f"  ⏳ متاحة حتى: `{g.end_date[:16].replace('T', ' ')} UTC`"
        )

    if upcoming:
        html_lines.append("")
        html_lines.append("🔮 <b>القادم قريباً (Mystery / Weekly):</b>")
        md_lines.append("")
        md_lines.append("🔮 **القادم قريباً (Mystery / Weekly):**")
        for u in upcoming[:2]:
            html_lines.append(
                f"• {html.escape(u.title)} — تبدأ <code>{u.start_date[:16].replace('T', ' ')} UTC</code>"
            )
            md_lines.append(
                f"- {u.title} — تبدأ `{u.start_date[:16].replace('T', ' ')} UTC`"
            )

    return "\n".join(html_lines), "\n".join(md_lines)


def _format_steam_alert(results: List[tuple[SteamPromoGame, bool, str]]) -> tuple[str, str]:
    html_lines = ["🔥 <b>ألعاب مجانية مدى الحياة (100% Off) على Steam!</b>", ""]
    md_lines = ["🔥 **ألعاب مجانية مدى الحياة (100% Off) على Steam!**", ""]

    for game, claimed, status_msg in results:
        icon = "✅ تم إضافتها تلقائياً لحسابك!" if claimed else f"⚠️ تحتاج استلام يدوي ({status_msg})"
        safe_title = html.escape(game.title)
        html_lines.append(
            f"• <b>{safe_title}</b>\n"
            f"  {html.escape(icon)}\n"
            f"  🔗 <a href=\"{game.store_url}\">افتح على Steam</a> (SubID: <code>{game.sub_id}</code>)"
        )
        md_lines.append(
            f"- **{game.title}**\n"
            f"  {icon}\n"
            f"  🔗 {game.store_url} (SubID: `{game.sub_id}`)"
        )

    return "\n".join(html_lines), "\n".join(md_lines)


def run(args: argparse.Namespace) -> int:
    country = os.getenv("EPIC_COUNTRY", "EG").upper()
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "").strip()
    steam_cookie = os.getenv("STEAM_LOGIN_SECURE", "").strip()
    steam_session = os.getenv("STEAM_SESSION_ID", "").strip()

    state = StateStore(args.state_file)
    dirty = False
    has_notifier = bool(tg_token and tg_chat) or bool(discord_url)
    exit_code = 0

    # 1. Epic Games Store
    if not args.steam_only:
        try:
            current_epic, upcoming_epic = fetch_epic_free_games(country=country)
            new_epic = [g for g in current_epic if not state.is_seen("epic_seen", g.offer_id)]
            print(f"[EPIC] Active freebies: {len(current_epic)} | New: {len(new_epic)}")
            if new_epic:
                msg_html, msg_md = _format_epic_alert(new_epic, upcoming_epic)
                if not args.dry_run:
                    sent = broadcast(msg_html, msg_md, tg_token, tg_chat, discord_url)
                    if sent:
                        for g in new_epic:
                            state.mark("epic_seen", g.offer_id, {"title": g.title, "end": g.end_date})
                        dirty = True
                    elif has_notifier:
                        exit_code = 1
                else:
                    print(msg_md)
        except Exception as exc:
            print(f"[ERROR] Epic Games check failed: {exc}", file=sys.stderr)

    # 2. Steam 100%-Off Free-to-Keep
    if not args.epic_only:
        try:
            steam_games = fetch_steam_free_to_keep(country=country)
            new_steam = [
                g
                for g in steam_games
                if not state.is_seen("steam_claimed", g.app_id)
                and not state.is_seen("steam_notified", g.app_id)
            ]
            print(f"[STEAM] Active 100%-off games: {len(steam_games)} | New: {len(new_steam)}")
            if new_steam:
                outcomes: List[tuple[SteamPromoGame, bool, str]] = []
                for g in new_steam:
                    if not args.dry_run and g.sub_id and steam_cookie and steam_session:
                        ok, note = claim_steam_license(
                            sub_id=g.sub_id,
                            app_id=g.app_id,
                            steam_login_secure=steam_cookie,
                            session_id=steam_session,
                        )
                    else:
                        ok = False
                        note = "Dry-run" if args.dry_run else "Cookies not set"
                    outcomes.append((g, ok, note))

                msg_html, msg_md = _format_steam_alert(outcomes)
                if not args.dry_run:
                    sent = broadcast(msg_html, msg_md, tg_token, tg_chat, discord_url)
                    for g, ok, note in outcomes:
                        if ok:
                            state.mark("steam_claimed", g.app_id, {"title": g.title, "sub_id": g.sub_id, "note": note})
                            dirty = True
                        elif sent:
                            state.mark("steam_notified", g.app_id, {"title": g.title, "sub_id": g.sub_id, "note": note})
                            dirty = True
                    if not sent and has_notifier:
                        exit_code = 1
                else:
                    print(msg_md)
        except Exception as exc:
            print(f"[ERROR] Steam check failed: {exc}", file=sys.stderr)

    if dirty and not args.dry_run:
        state.save()
        print("[STATE] Updated state.json")

    return exit_code


def main() -> int:
    parser = argparse.ArgumentParser(description="Epic Games & Steam Free Games Autopilot")
    parser.add_argument("--dry-run", action="store_true", help="Print findings without claiming or saving state")
    parser.add_argument("--epic-only", action="store_true", help="Check Epic Games Store only")
    parser.add_argument("--steam-only", action="store_true", help="Check Steam 100%%-off games only")
    parser.add_argument("--state-file", default="data/state.json", help="Path to JSON state tracker")
    return run(parser.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
