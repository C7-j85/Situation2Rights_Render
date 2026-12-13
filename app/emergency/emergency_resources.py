"""Emergency contacts come ONLY from data/manifests/emergency_resources.json entries that carry a
source_url and verified=true. The shipped file is empty: no telephone numbers are invented."""
from __future__ import annotations

import json

from app.config import get_settings


def load_verified_resources() -> list[dict]:
    p = get_settings().manifests_dir / "emergency_resources.json"
    if not p.exists():
        return []
    return [r for r in json.loads(p.read_text("utf-8")).get("resources", []) if r.get("verified") is True and r.get("source_url")]
