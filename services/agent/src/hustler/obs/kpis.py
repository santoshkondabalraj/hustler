"""Lightweight KPI / metric hooks (doc §4 observability + §5 KPIs).

A minimal recorder for per-node instrumentation: latency, tool/failure counts, tracking
resolution outcome, Sterling sync direction/outcome, truncation events. In v1 it logs
structured events; swap the sink for a metrics backend later. KPIs from §8 (edit distance,
review rounds, approval rate) are derived from the persisted ``content_reviews`` table.
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass, field

logger = logging.getLogger("hustler.kpi")


@dataclass
class KPIRecorder:
    events: list[dict] = field(default_factory=list)

    def record(self, name: str, **fields) -> None:
        event = {"event": name, **fields}
        self.events.append(event)
        logger.info("kpi", extra={"kpi": event})

    @contextmanager
    def node(self, name: str, *, monotonic=time.monotonic):
        start = monotonic()
        status = "ok"
        try:
            yield
        except Exception:
            status = "error"
            raise
        finally:
            self.record("node", node=name, status=status, latency_ms=int((monotonic() - start) * 1000))


_default = KPIRecorder()


def get_recorder() -> KPIRecorder:
    return _default
