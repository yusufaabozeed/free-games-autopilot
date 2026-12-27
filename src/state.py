"""Persistent JSON state manager to avoid duplicate claims and alerts."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

DEFAULT_STATE: Dict[str, Dict[str, Any]] = {
    "epic_seen": {},
    "steam_claimed": {},
    "steam_notified": {},
    "steam_deals_notified": {},
}


class StateStore:
    def __init__(self, path: str | Path = "data/state.json") -> None:
        self.path = Path(path)
        self.data: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if not self.path.exists():
            return {k: dict(v) for k, v in DEFAULT_STATE.items()}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {k: dict(v) for k, v in DEFAULT_STATE.items()}
        merged = {k: dict(v) for k, v in DEFAULT_STATE.items()}
        for key in merged:
            if isinstance(raw.get(key), dict):
                merged[key] = raw[key]
        return merged

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    def is_seen(self, bucket: str, item_id: str) -> bool:
        return str(item_id) in self.data.get(bucket, {})

    def mark(self, bucket: str, item_id: str, meta: Dict[str, Any]) -> None:
        self.data.setdefault(bucket, {})[str(item_id)] = {
            **meta,
            "recorded_at": self._now_iso(),
        }
