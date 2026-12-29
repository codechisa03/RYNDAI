"""Sequential multi-task queue with emergency-stop and interruption support."""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from backend.security.emergency_stop import EmergencyStopController


@dataclass
class QueuedTask:
    task_id: str
    objective: str
    status: str = "queued"
    result: Any = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


TaskRunner = Callable[[QueuedTask], Awaitable[Any]]


class TaskQueue:
    """Executes multiple user tasks sequentially without input collisions."""

    def __init__(self, emergency_stop: EmergencyStopController) -> None:
        self.emergency_stop = emergency_stop
        self._queue: asyncio.Queue[QueuedTask] = asyncio.Queue()
        self._tasks: dict[str, QueuedTask] = {}
        self._worker: asyncio.Task[None] | None = None
        self._runner: TaskRunner | None = None

    def start(self, runner: TaskRunner) -> None:
        self._runner = runner
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._worker:
            self._worker.cancel()
            try:
                await self._worker
            except asyncio.CancelledError:
                pass
            self._worker = None

    async def enqueue(self, objective: str, metadata: dict[str, Any] | None = None) -> QueuedTask:
        task = QueuedTask(
            task_id=f"qtask_{uuid.uuid4().hex[:8]}",
            objective=objective,
            metadata=metadata or {},
        )
        self._tasks[task.task_id] = task
        await self._queue.put(task)
        return task

    def list_tasks(self) -> list[QueuedTask]:
        return list(self._tasks.values())

    def get(self, task_id: str) -> QueuedTask | None:
        return self._tasks.get(task_id)

    async def clear(self) -> int:
        cleared = 0
        while not self._queue.empty():
            try:
                task = self._queue.get_nowait()
                task.status = "cancelled"
                self._queue.task_done()
                cleared += 1
            except asyncio.QueueEmpty:
                break
        return cleared

    async def _loop(self) -> None:
        while True:
            task = await self._queue.get()
            try:
                if self.emergency_stop.is_stopped:
                    task.status = "cancelled"
                    continue
                task.status = "running"
                if self._runner:
                    task.result = await self._runner(task)
                task.status = "completed"
            except asyncio.CancelledError:
                task.status = "cancelled"
                raise
            except Exception as exc:
                task.status = "failed"
                task.error = str(exc)
            finally:
                self._queue.task_done()

