from collections import deque
from dataclasses import dataclass
from threading import RLock

from pydantic import BaseModel


HISTORY_CAPACITY = 20


@dataclass(frozen=True)
class SimulationHistoryEntry:
    id: int
    input: BaseModel
    result: BaseModel


class SimulationHistory:
    """Thread-safe, bounded history for completed simulation steps."""

    def __init__(self) -> None:
        self._records: deque[SimulationHistoryEntry] = deque(maxlen=HISTORY_CAPACITY)
        self._next_id = 1
        self._lock = RLock()

    def add(self, input_data: BaseModel, result: BaseModel) -> SimulationHistoryEntry:
        with self._lock:
            entry = SimulationHistoryEntry(
                id=self._next_id,
                input=input_data.model_copy(deep=True),
                result=result.model_copy(deep=True),
            )
            self._records.append(entry)
            self._next_id += 1
            return entry

    def latest(self, limit: int = HISTORY_CAPACITY) -> list[SimulationHistoryEntry]:
        with self._lock:
            return list(reversed(self._records))[:limit]
