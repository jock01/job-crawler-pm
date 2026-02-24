from .base import BaseAdapter
from .mock_adapter import MockAdapter
try:
    from .playwright_site import PlaywrightSiteAdapter
except Exception:  # pragma: no cover - optional runtime dependency
    PlaywrightSiteAdapter = None

__all__ = ["BaseAdapter", "MockAdapter", "PlaywrightSiteAdapter"]
