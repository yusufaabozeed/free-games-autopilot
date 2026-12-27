"""Epic Games Store free promotions monitor using Epic's official catalog endpoint."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import requests

EPIC_FREE_GAMES_URL = (
    "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
)


@dataclass
class EpicGame:
    offer_id: str
    namespace: str
    title: str
    store_url: str
    checkout_url: str
    original_price: str
    start_date: str
    end_date: str
    is_upcoming: bool = False


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _extract_slug(elem: Dict[str, Any]) -> Optional[str]:
    catalog_ns = elem.get("catalogNs") or {}
    mappings = catalog_ns.get("mappings") or []
    for mapping in mappings:
        slug = mapping.get("pageSlug")
        if slug:
            return slug
    for key in ("productSlug", "urlSlug"):
        val = elem.get(key)
        if val and val != "[]":
            return str(val).split("/")[0]
    return None


def parse_epic_catalog(
    payload: Dict[str, Any],
    now: Optional[datetime] = None,
) -> Tuple[List[EpicGame], List[EpicGame]]:
    """Split Epic catalog JSON into (current_free_games, upcoming_free_games)."""
    now = now or datetime.now(timezone.utc)
    elements = (
        payload.get("data", {})
        .get("Catalog", {})
        .get("searchStore", {})
        .get("elements", [])
    )

    current_free: List[EpicGame] = []
    upcoming_free: List[EpicGame] = []

    for elem in elements:
        offer_id = str(elem.get("id") or "")
        namespace = str(elem.get("namespace") or "")
        title = str(elem.get("title") or "Unknown Game").strip()
        if not offer_id or not namespace:
            continue

        promotions = elem.get("promotions") or {}
        price_info = (elem.get("price") or {}).get("totalPrice") or {}
        raw_fmt_price = (price_info.get("fmtPrice") or {}).get("originalPrice")
        fmt_price = (
            str(raw_fmt_price)
            if raw_fmt_price and str(raw_fmt_price).strip() not in ("0", "0.00")
            else "Paid"
        )
        slug = _extract_slug(elem)
        store_url = (
            f"https://store.epicgames.com/p/{slug}"
            if slug
            else "https://store.epicgames.com/free-games"
        )
        checkout_url = (
            f"https://store.epicgames.com/purchase?offers=1-{namespace}-{offer_id}"
        )

        # 1) Currently active 100%-off promotions
        for group in promotions.get("promotionalOffers") or []:
            for offer in group.get("promotionalOffers") or []:
                discount = (offer.get("discountSetting") or {}).get(
                    "discountPercentage"
                )
                start_dt = _parse_iso(offer.get("startDate"))
                end_dt = _parse_iso(offer.get("endDate"))
                is_free_now = discount == 0 or price_info.get("discountPrice") == 0
                in_window = (
                    start_dt is not None
                    and end_dt is not None
                    and start_dt <= now <= end_dt
                )
                if is_free_now and in_window:
                    current_free.append(
                        EpicGame(
                            offer_id=offer_id,
                            namespace=namespace,
                            title=title,
                            store_url=store_url,
                            checkout_url=checkout_url,
                            original_price=str(fmt_price),
                            start_date=str(offer.get("startDate") or ""),
                            end_date=str(offer.get("endDate") or ""),
                            is_upcoming=False,
                        )
                    )
                    break

        # 2) Upcoming free / Mystery Game promotions
        for group in promotions.get("upcomingPromotionalOffers") or []:
            for offer in group.get("promotionalOffers") or []:
                discount = (offer.get("discountSetting") or {}).get(
                    "discountPercentage"
                )
                start_dt = _parse_iso(offer.get("startDate"))
                if discount == 0 and start_dt is not None and start_dt > now:
                    upcoming_free.append(
                        EpicGame(
                            offer_id=offer_id,
                            namespace=namespace,
                            title=title,
                            store_url=store_url,
                            checkout_url=checkout_url,
                            original_price=str(fmt_price),
                            start_date=str(offer.get("startDate") or ""),
                            end_date=str(offer.get("endDate") or ""),
                            is_upcoming=True,
                        )
                    )
                    break

    return current_free, upcoming_free


def fetch_epic_free_games(
    country: str = "EG",
    locale: str = "en-US",
    timeout: int = 20,
) -> Tuple[List[EpicGame], List[EpicGame]]:
    """Fetch current and upcoming Epic Games Store freebies."""
    resp = requests.get(
        EPIC_FREE_GAMES_URL,
        params={
            "locale": locale,
            "country": country,
            "allowCountries": country,
        },
        headers={"User-Agent": "FreeGamesAutopilot/1.0"},
        timeout=timeout,
    )
    resp.raise_for_status()
    return parse_epic_catalog(resp.json())
