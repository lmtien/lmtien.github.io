---
title: "Trying Temporal.io: What Happens If I Stop the Worker?"
excerpt: "I changed the input from $25 to $99 while my Python worker was offline. Temporal replayed the workflow, retried a failed Activity and gave me one $25 credit."
date: 2026-12-16 06:42:00 +0800
categories:
  - Software-Development
tags:
  - temporal
  - python
  - distributed-systems
  - sqlite
header:
  teaser: /assets/images/post/2026-12-16-temporal-flow.svg
---

I kept seeing the word *replay* while reading about [Temporal](https://temporal.io/). One detail bothered me. If my code runs again after a restart, what happens when the data it read has changed?

So I put `2500` in a text file and wrote a small Python workflow that reads the amount in cents, waits for approval, then issues store credit. My entire store is one SQLite table.

I stopped the worker, changed the file to `9900`, sent the approval and started a new worker. **The credit was still $25.** Then I checked how many times the code that writes the credit had run. Twice.

![The first worker reads $25. While it is offline I change the file to $99 and send approval. The new worker uses the $25 recorded in Temporal's history.](/assets/images/post/2026-12-16-temporal-flow.svg){: .align-center}

## Where did the $25 live?

Temporal is a platform for running workflows that can outlive the processes that start them. The **Workflow** decides what happens next. **Activities** do the I/O, like reading the file or writing to SQLite. A **Worker** is my Python process. It polls a task queue named `credits` and runs both kinds of code.

The Temporal server runs separately. I left it running throughout the experiment. It keeps an [event history](https://docs.temporal.io/encyclopedia/event-history/event-history-python) for each execution, including the result of the first Activity.

Here's the part of [credit.py](/assets/code/temporal-demo/credit.py) I was curious about. I initialize `self.approved` to `False` in the constructor.

```python
@workflow.signal
def approve(self) -> None:
    self.approved = True

@workflow.run
async def run(self) -> int:
    cents = await workflow.execute_activity(
        read_amount,
        start_to_close_timeout=timedelta(seconds=10),
        retry_policy=RetryPolicy(maximum_attempts=3),
    )
    await workflow.wait_condition(lambda: self.approved)
    return await workflow.execute_activity(
        post_credit,
        args=[workflow.info().workflow_id, cents],
        start_to_close_timeout=timedelta(seconds=10),
        retry_policy=RetryPolicy(maximum_attempts=3),
    )
```

On a fresh worker, the SDK runs the Workflow code again. When it reaches the first `await`, it finds the matching completed Activity in history and supplies `2500`. The file stays closed. The recorded `approve` Signal sets the flag, so the Workflow can schedule `post_credit`.

That's why [Workflow code needs to be deterministic](https://docs.temporal.io/workflow-definition). Reading the file directly inside `run()` would make the value depend on when I replayed it. The ten-second timeouts above apply to each Activity attempt. The wait for approval has no deadline in this example.

## Try it with the worker offline

I used Linux, Python 3.12, the Temporal Python SDK 1.38.0 and [Temporal CLI 1.10.2](https://github.com/temporalio/cli/releases/tag/v1.10.2). [Install the CLI](https://docs.temporal.io/cli/setup-cli), then download and unzip [my Python demo and saved history](/assets/code/temporal-demo.zip). Open three terminals in the fresh `temporal-demo` directory.

**Terminal A** — start the local development server and leave it running.

```bash
temporal server start-dev --db-filename temporal.db
```

**Terminal B** — install the SDK and start the worker.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
echo 2500 > amount.txt
.venv/bin/python worker.py
```

**Terminal C** — start one credit request and inspect its history.

```bash
temporal workflow start --type StoreCredit \
  --task-queue credits --workflow-id credit-73
temporal workflow show --workflow-id credit-73
```

Wait until you see `ActivityTaskCompleted` followed by a `WorkflowTaskCompleted`. Run the `show` command again if needed. This matters because the worker prints the amount *before* Temporal records it.

Stop **B** with Ctrl+C and wait for the shell prompt. In **C**, change the file and approve the request.

```bash
echo 9900 > amount.txt
temporal workflow signal --workflow-id credit-73 --name approve
.venv/bin/python check.py
```

My terminal said `Signal workflow succeeded`, followed by `No credits.db yet`. A [Signal](https://docs.temporal.io/develop/python/workflows/message-passing) succeeds when the server accepts it. The worker can handle it later.

[![Temporal Web UI showing the result 2500 at event 7, the approve Signal at 11, a task timeout at 13 and a new task at 14.](/assets/images/post/2026-12-16-temporal-signal.png)](/assets/images/post/2026-12-16-temporal-signal.png)

*Open [the local Web UI](http://localhost:8233), select `credit-73` and click Event History. My screenshot shows the newest event first. Read up from #7. The red row at #13 caught my eye. Temporal tried the old worker's [sticky queue](https://docs.temporal.io/sticky-execution), timed out, then put the task back on `credits` at #14. The approval was still there at #11.*

Restart **B** with `.venv/bin/python worker.py`. Expect a traceback. I put a failure in the demo on purpose. In **C**, check the outcome.

```bash
temporal workflow result --workflow-id credit-73
.venv/bin/python check.py
```

```text
Results:
  Status          COMPLETED
  Result          2500
  ResultEncoding  json/plain
amount.txt: 9900
credit-73 2500
```

[![Temporal's compact history shows read_amount on attempt one, the approve Signal, and post_credit on attempt two. The completed result is 2500.](/assets/images/post/2026-12-16-temporal-result.png)](/assets/images/post/2026-12-16-temporal-result.png)

## Why did the write run twice?

In [activities.py](/assets/code/temporal-demo/activities.py) I raised an exception **after SQLite committed** the first insert. Temporal received a failure, so it retried the Activity. My [retry policy](https://docs.temporal.io/develop/python/best-practices/error-handling) allows three attempts in total. Here's the [restarted worker's output](/assets/code/temporal-demo/evidence/worker.txt).

```text
post_credit: attempt=1 inserted=1
post_credit: attempt=2 inserted=0
```

The second attempt found an existing credit. I used the request ID as the primary key and wrote the insert this way.

```sql
INSERT INTO credits VALUES (?, ?)
ON CONFLICT(request_id) DO NOTHING
```

The Activity also checks that the stored amount matches. **Replay** recovered the earlier read. **Retry** ran the write again. SQLite's unique key is what kept me from issuing two credits. For a payment API, I'd look for [idempotency support](https://docs.temporal.io/activity-definition) at the provider and send the same key on every attempt.

You can stop both processes now. To try replay on its own, run `.venv/bin/python replay.py`. It checks the Workflow code against [my saved history](/assets/code/temporal-demo/evidence/completed.json) offline, without running either Activity.

## Would I use it for this?

For one approval and one insert, I'd probably keep a pending row in my existing database. I'd reach for Temporal when that approval also has to expire, trigger reminders and coordinate a few services, each of which can fail independently.

There's one business decision I'd make first. Did the reviewer approve the original $25 or whatever amount is on file today? My demo assumes the original $25. In a real app I'd show the reviewer that exact amount and require a new approval if it changed. Temporal can remember the number. I still have to decide which number the customer should get.
