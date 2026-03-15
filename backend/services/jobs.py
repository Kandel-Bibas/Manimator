import asyncio
from typing import Any


class JobManager:
    """Manages per-job SSE queues and running processes."""

    def __init__(self):
        self._queues: dict[str, asyncio.Queue] = {}
        self._processes: dict[str, asyncio.subprocess.Process] = {}

    def register(self, job_id: str) -> asyncio.Queue:
        queue = asyncio.Queue()
        self._queues[job_id] = queue
        return queue

    def unregister(self, job_id: str):
        self._queues.pop(job_id, None)

    def get_queue(self, job_id: str) -> asyncio.Queue | None:
        return self._queues.get(job_id)

    async def emit(self, job_id: str, event: dict[str, Any]):
        queue = self._queues.get(job_id)
        if queue:
            await queue.put(event)

    def store_process(self, job_id: str, process):
        self._processes[job_id] = process

    def remove_process(self, job_id: str):
        self._processes.pop(job_id, None)

    def get_process(self, job_id: str):
        return self._processes.get(job_id)


# Global singleton
job_manager = JobManager()
