import asyncio

import pytest

from nexus.orchestration import execute
from nexus.planning import outline


def test_parallel_join():
    async def run():
        plan = outline("Startup financial model and competitor analysis")
        active = peak = 0
        ready = asyncio.Event()

        async def work(task, inputs):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            if task.key in ("T02", "T03"):
                if active == 2:
                    ready.set()
                await asyncio.wait_for(ready.wait(), 2)
            if task.key == "T04":
                assert inputs == {"T02": "done", "T03": "done"}
            active -= 1
            return "done"

        result = await execute(plan, work, {}, 2)
        assert peak == 2 and len(result) == 5
        assert await execute(plan, work, result, 1) == result
        with pytest.raises(ValueError):
            await execute(plan, work, {}, 9)

    asyncio.run(run())


def test_cancel():
    async def run():
        started = asyncio.Event()
        closed = asyncio.Event()

        async def work(task, inputs):
            started.set()
            try:
                await asyncio.sleep(30)
            finally:
                closed.set()
            return "unreachable"

        job = asyncio.create_task(execute(outline("Build a website"), work, {}))
        await asyncio.wait_for(started.wait(), 3)
        job.cancel()
        with pytest.raises(asyncio.CancelledError):
            await job
        assert closed.is_set()

    asyncio.run(run())
