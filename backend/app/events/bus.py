"""Async SSE event broadcaster for live task collaboration rooms."""

import asyncio
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any


class TaskEventBus:
    """In-process pub/sub bus delivering real-time task events to SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._history: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def subscribe(self, task_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        for past in self._history.get(task_id, []):
            queue.put_nowait(past)
        self._subscribers[task_id].add(queue)
        return queue

    def unsubscribe(self, task_id: str, queue: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers[task_id].discard(queue)

    async def publish(self, task_id: str, event_type: str, data: dict[str, Any]) -> None:
        event = {
            "task_id": task_id,
            "event_type": event_type,
            "timestamp": datetime.now(UTC).isoformat(),
            "data": data,
        }
        self._history[task_id].append(event)
        if len(self._history[task_id]) > 100:
            self._history[task_id] = self._history[task_id][-100:]
        for queue in list(self._subscribers.get(task_id, set())):
            if not queue.full():
                await queue.put(event)


event_bus = TaskEventBus()
