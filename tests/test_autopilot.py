"""Unit tests for Epic parser, Steam parser, and StateStore."""

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest

from src.epic_monitor import parse_epic_catalog
from src.state import StateStore
from src.steam_claimer import extract_free_sub_id, parse_steam_search_items


class TestAutopilot(unittest.TestCase):
    def test_epic_parser_active_and_upcoming(self) -> None:
        now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
        sample = {
            "data": {
                "Catalog": {
                    "searchStore": {
                        "elements": [
                            {
                                "id": "offer123",
                                "namespace": "ns456",
                                "title": "Mystery AAA Game",
                                "catalogNs": {"mappings": [{"pageSlug": "mystery-aaa-game"}]},
                                "price": {
                                    "totalPrice": {
                                        "discountPrice": 0,
                                        "fmtPrice": {"originalPrice": "$29.99"},
                                    }
                                },
                                "promotions": {
                                    "promotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-26T16:00:00.000Z",
                                                    "endDate": "2026-12-28T16:00:00.000Z",
                                                    "discountSetting": {"discountPercentage": 0},
                                                }
                                            ]
                                        }
                                    ],
                                    "upcomingPromotionalOffers": [],
                                },
                            },
                            {
                                "id": "offer999",
                                "namespace": "ns999",
                                "title": "Mystery Game #12",
                                "urlSlug": "mystery-12",
                                "price": {"totalPrice": {"fmtPrice": {"originalPrice": "$0"}}},
                                "promotions": {
                                    "promotionalOffers": [],
                                    "upcomingPromotionalOffers": [
                                        {
                                            "promotionalOffers": [
                                                {
                                                    "startDate": "2026-12-28T16:00:00.000Z",
                                                    "endDate": "2026-12-29T16:00:00.000Z",
                                                    "discountSetting": {"discountPercentage": 0},
                                                }
                                            ]
                                        }
                                    ],
                                },
                            },
                        ]
                    }
                }
            }
        }
        active, upcoming = parse_epic_catalog(sample, now=now)
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0].title, "Mystery AAA Game")
        self.assertIn("offers=1-ns456-offer123", active[0].checkout_url)
        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0].title, "Mystery Game #12")

    def test_steam_search_and_sub_extraction(self) -> None:
        search_payload = {
            "items": [
                {
                    "name": "Cool Paid Game Free Today",
                    "logo": "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/570940/capsule.jpg",
                }
            ]
        }
        items = parse_steam_search_items(search_payload)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].app_id, "570940")

        details_payload = {
            "570940": {
                "success": True,
                "data": {
                    "is_free": False,
                    "package_groups": [
                        {
                            "subs": [
                                {
                                    "packageid": 987654,
                                    "percent_savings": 100,
                                    "price_in_cents_with_discount": 0,
                                }
                            ]
                        }
                    ],
                },
            }
        }
        self.assertEqual(extract_free_sub_id(details_payload, "570940"), "987654")

    def test_state_store_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "state.json"
            store = StateStore(p)
            self.assertFalse(store.is_seen("epic_seen", "offer123"))
            store.mark("epic_seen", "offer123", {"title": "Test"})
            store.save()

            reloaded = StateStore(p)
            self.assertTrue(reloaded.is_seen("epic_seen", "offer123"))


if __name__ == "__main__":
    unittest.main()
