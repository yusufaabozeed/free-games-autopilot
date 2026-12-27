"""Steam 100%-off free-to-keep monitor and automated license claimer."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import requests

STEAM_SEARCH_FREE_URL = "https://store.steampowered.com/search/results/"
STEAM_APPDETAILS_URL = "https://store.steampowered.com/api/appdetails"
STEAM_ADD_LICENSE_URL = "https://store.steampowered.com/checkout/addfreelicense/{sub_id}"

APP_ID_RE = re.compile(r"/apps?/(\d+)")


@dataclass
class SteamPromoGame:
    app_id: str
    title: str
    store_url: str
    sub_id: Optional[str] = None
    discount_percent: int = 100
    original_price: str = ""
    final_price: str = "Free"


def parse_steam_search_items(
    payload: Dict[str, Any],
) -> List[SteamPromoGame]:
    """Extract app IDs and titles from Steam's JSON search endpoint."""
    games: List[SteamPromoGame] = []
    seen: set[str] = set()
    for item in payload.get("items") or []:
        name = str(item.get("name") or "").strip()
        logo = str(item.get("logo") or "")
        match = APP_ID_RE.search(logo)
        if not match or not name:
            continue
        app_id = match.group(1)
        if app_id in seen:
            continue
        seen.add(app_id)
        games.append(
            SteamPromoGame(
                app_id=app_id,
                title=name,
                store_url=f"https://store.steampowered.com/app/{app_id}/",
            )
        )
    return games


def extract_free_sub_id(app_details: Dict[str, Any], app_id: str) -> Optional[str]:
    """Find the free-to-keep package/sub ID (100% off) from Steam appdetails JSON."""
    entry = app_details.get(str(app_id)) or {}
    if not entry.get("success"):
        return None
    data = entry.get("data") or {}
    price_overview = data.get("price_overview") or {}
    is_100_off_overview = price_overview.get("discount_percent") == 100
    is_free = bool(data.get("is_free"))

    for group in data.get("package_groups") or []:
        for sub in group.get("subs") or []:
            price_cents = sub.get("price_in_cents_with_discount")
            pct = sub.get("percent_savings", 0)
            pct_text = str(sub.get("percent_savings_text") or "")
            opt_text = str(sub.get("option_text") or "").lower()
            is_free_lic = bool(sub.get("is_free_license"))
            is_promo_sub = (
                (pct == 100)
                or ("-100%" in pct_text)
                or (
                    is_free_lic
                    and (is_100_off_overview or "free promotional" in opt_text)
                )
                or (not is_free and is_free_lic)
            )
            if price_cents == 0 and is_promo_sub:
                pkg_id = sub.get("packageid")
                if pkg_id:
                    return str(pkg_id)
    return None


def fetch_steam_free_to_keep(
    country: str = "EG",
    timeout: int = 20,
) -> List[SteamPromoGame]:
    """Fetch paid Steam games currently discounted 100% off (free to keep)."""
    resp = requests.get(
        STEAM_SEARCH_FREE_URL,
        params={
            "query": "",
            "maxprice": "free",
            "specials": "1",
            "cc": country,
            "json": "1",
        },
        headers={"User-Agent": "FreeGamesAutopilot/1.0"},
        timeout=timeout,
    )
    resp.raise_for_status()
    candidates = parse_steam_search_items(resp.json())

    verified: List[SteamPromoGame] = []
    for game in candidates:
        try:
            det_resp = requests.get(
                STEAM_APPDETAILS_URL,
                params={"appids": game.app_id, "cc": country},
                headers={"User-Agent": "FreeGamesAutopilot/1.0"},
                timeout=timeout,
            )
            det_resp.raise_for_status()
            details = det_resp.json()
        except requests.RequestException:
            continue

        sub_id = extract_free_sub_id(details, game.app_id)
        if sub_id:
            game.sub_id = sub_id
            verified.append(game)

    return verified


def claim_steam_license(
    sub_id: str,
    app_id: str,
    steam_login_secure: str,
    session_id: str,
    timeout: int = 20,
) -> Tuple[bool, str]:
    """Claim a free Steam package directly using Steam web session cookies."""
    if not steam_login_secure or not session_id:
        return False, "Steam session cookies not configured"

    url = STEAM_ADD_LICENSE_URL.format(sub_id=sub_id)
    resp = requests.post(
        url,
        data={"action": "add_to_cart", "sessionid": session_id},
        cookies={
            "steamLoginSecure": steam_login_secure,
            "sessionid": session_id,
        },
        headers={
            "User-Agent": "FreeGamesAutopilot/1.0",
            "Referer": f"https://store.steampowered.com/app/{app_id}/",
            "X-Requested-With": "XMLHttpRequest",
        },
        timeout=timeout,
    )
    if resp.status_code != 200:
        return False, f"HTTP {resp.status_code}"

    text = resp.text.lower()
    if "has been added to your account" in text or "already in your steam library" in text or "success" in text:
        return True, "Claimed successfully"
    if "login" in text or "sign in" in text:
        return False, "Steam cookies expired — refresh STEAM_LOGIN_SECURE & STEAM_SESSION_ID"
    return True, "Request accepted (verify in Steam Library)"
