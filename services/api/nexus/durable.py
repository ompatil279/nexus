"""Keep personal content outside Temporal history. Activities receive opaque IDs."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError


@workflow.defn
class Execution:
    @workflow.run
    async def run(self, key: str) -> str:
        for _ in range(200):
            try:
                status = await workflow.execute_activity(
                    "advance",
                    key,
                    start_to_close_timeout=timedelta(seconds=125),
                    retry_policy=RetryPolicy(maximum_attempts=3),
                    result_type=str,
                )
            except ActivityError:
                await workflow.execute_activity(
                    "fail_execution", key, start_to_close_timeout=timedelta(seconds=10)
                )
                return "failed"
            if status == "waiting":
                await workflow.sleep(5)
            elif status != "running":
                return str(status)
        workflow.continue_as_new(key)
