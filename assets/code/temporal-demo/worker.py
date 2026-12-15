import asyncio
from concurrent.futures import ThreadPoolExecutor

from temporalio.client import Client
from temporalio.worker import Worker

from activities import post_credit, read_amount
from credit import StoreCredit


async def main() -> None:
    client = await Client.connect("localhost:7233")
    with ThreadPoolExecutor(max_workers=4) as pool:
        worker = Worker(
            client,
            task_queue="credits",
            workflows=[StoreCredit],
            activities=[read_amount, post_credit],
            activity_executor=pool,
            max_concurrent_activities=4,
        )
        print("Listening on credits", flush=True)
        await worker.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
