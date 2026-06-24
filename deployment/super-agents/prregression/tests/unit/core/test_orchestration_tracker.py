import asyncio
import pytest

from core.concurrency import ThreadSafeOrchestrationTracker


@pytest.fixture
def tracker():
    return ThreadSafeOrchestrationTracker(max_history=5)


class TestThreadSafeOrchestrationTracker:

    @pytest.mark.asyncio
    async def test_start_orchestration(self, tracker):
        await tracker.start_orchestration("orch-1")
        status = tracker.get_status("orch-1")

        assert status["status"] == "running"
        assert status["orchestration_active"] is True
        assert status["progress"] == 0

    @pytest.mark.asyncio
    async def test_update_agent_status(self, tracker):
        await tracker.start_orchestration("orch-1")
        await tracker.update_agent_status("agent-x", "processing", "orch-1")

        status = tracker.get_status("orch-1")
        assert status["current_agent"] == "agent-x"
        assert "agent-x" in status["agent_statuses"]

    @pytest.mark.asyncio
    async def test_complete_orchestration(self, tracker):
        await tracker.start_orchestration("orch-1")
        await tracker.complete_orchestration("orch-1")

        status = tracker.get_status("orch-1")
        assert status["status"] == "completed"
        assert status["progress"] == 100
        assert status["orchestration_active"] is False

    @pytest.mark.asyncio
    async def test_get_status_returns_copy(self, tracker):
        await tracker.start_orchestration("orch-1")
        status = tracker.get_status("orch-1")
        status["status"] = "modified"

        original = tracker.get_status("orch-1")
        assert original["status"] == "running"

    @pytest.mark.asyncio
    async def test_cleanup_old_orchestrations(self, tracker):
        for i in range(6):
            await tracker.start_orchestration(f"orch-{i}")
            await tracker.complete_orchestration(f"orch-{i}")

        await tracker.start_orchestration("orch-final")

        all_statuses = tracker.get_all_statuses()
        assert len(all_statuses) <= tracker.max_history + 1
