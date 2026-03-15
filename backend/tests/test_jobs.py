import asyncio
import pytest

from services.jobs import JobManager, job_manager


def test_job_manager_register_and_get_queue():
    manager = JobManager()
    queue = manager.register("job-1")
    assert queue is not None
    assert manager.get_queue("job-1") is queue


def test_job_manager_unregister():
    manager = JobManager()
    manager.register("job-2")
    manager.unregister("job-2")
    assert manager.get_queue("job-2") is None


@pytest.mark.asyncio
async def test_emit_sends_to_queue():
    manager = JobManager()
    queue = manager.register("job-3")
    await manager.emit("job-3", {"status": "generating"})
    event = queue.get_nowait()
    assert event["status"] == "generating"


def test_store_and_get_process():
    manager = JobManager()
    mock_process = "fake-process"
    manager.store_process("job-4", mock_process)
    assert manager.get_process("job-4") is mock_process
    manager.remove_process("job-4")
    assert manager.get_process("job-4") is None
