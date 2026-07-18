import time
from threading import Lock
from typing import Optional


class AnomalyState:
    """
    Tracks which services currently have a synthetic anomaly pattern
    injected, and for how much longer. Read by the telemetry generator
    loop every tick to decide whether to emit baseline or anomalous
    values for a given service.

    In-memory and single-process by design for Day 3 — this is a dev/demo
    telemetry simulator, not real infra. If this ever needed to survive
    across multiple backend workers, it'd move to Redis (already in the
    stack) instead of process memory.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._active: dict[str, dict] = {}  # service_name -> {"pattern": str, "expires_at": float}

    def start(self, service_name: str, pattern: str, duration_seconds: int) -> None:
        with self._lock:
            self._active[service_name] = {
                "pattern": pattern,
                "expires_at": time.time() + duration_seconds,
            }

    def get_active(self, service_name: str) -> Optional[dict]:
        with self._lock:
            entry = self._active.get(service_name)
            if entry and entry["expires_at"] > time.time():
                return entry
            return None

    def list_active(self) -> dict[str, dict]:
        with self._lock:
            now = time.time()
            return {
                svc: entry for svc, entry in self._active.items() if entry["expires_at"] > now
            }

    def expire_stale(self) -> None:
        with self._lock:
            now = time.time()
            self._active = {
                svc: entry for svc, entry in self._active.items() if entry["expires_at"] > now
            }

    def clear(self, service_name: str) -> None:
        with self._lock:
            self._active.pop(service_name, None)


# Single shared instance — imported by both the generator loop and the API router
anomaly_state = AnomalyState()
