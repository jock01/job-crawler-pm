from __future__ import annotations

from abc import ABC, abstractmethod

from ..models import CrawlContext, JobRecord


class BaseAdapter(ABC):
    @abstractmethod
    def crawl(self, context: CrawlContext) -> list[JobRecord]:
        raise NotImplementedError

