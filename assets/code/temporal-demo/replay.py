"""Check the bundled execution against the Workflow code, offline."""
import asyncio
from pathlib import Path

from temporalio.client import WorkflowHistory
from temporalio.worker import Replayer

from credit import StoreCredit


async def main() -> None:
    data = Path(__file__).parent / "evidence" / "completed.json"
    history = WorkflowHistory.from_json("credit-73", data.read_text())
    await Replayer(workflows=[StoreCredit]).replay_workflow(history)
    print("Replayed credit-73 successfully")


if __name__ == "__main__":
    asyncio.run(main())
