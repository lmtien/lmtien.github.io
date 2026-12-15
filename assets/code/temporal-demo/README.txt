Store credit with Temporal
==========================

Local demo for a single request. All amounts are cents. No real money moves.
Tested on Linux with Python 3.12, temporalio 1.38.0 and Temporal CLI 1.10.2.
Start in a fresh copy of temporal-demo. Use the same directory in each shell.

1. Set up Python

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt

To check the saved run offline, run .venv/bin/python replay.py from the
downloaded ZIP. It includes the evidence directory from the original run.
The SDK checks Workflow replay compatibility without calling either Activity.

2. Run the experiment

Install the CLI from https://docs.temporal.io/cli/setup-cli and put temporal
on your PATH. Use an isolated local dev server with no other workers.

Terminal A (leave running)

    temporal server start-dev --db-filename temporal.db

Terminal B

    echo 2500 > amount.txt
    .venv/bin/python worker.py

Terminal C

    temporal workflow start --type StoreCredit --task-queue credits --workflow-id credit-73
    temporal workflow show --workflow-id credit-73

Wait for ActivityTaskCompleted and the following WorkflowTaskCompleted in the
history. Repeat the show command if needed. Stop B with Ctrl+C and wait for
the shell prompt. Keep A running.

Terminal C

    echo 9900 > amount.txt
    temporal workflow signal --workflow-id credit-73 --name approve
    temporal workflow show --workflow-id credit-73
    .venv/bin/python check.py

Look for WorkflowExecutionSignaled. No credits.db should exist yet.

Terminal B

    .venv/bin/python worker.py

The first post_credit attempt deliberately raises an exception after commit.
Expect a traceback followed by a retry that inserts zero rows.

Terminal C

    temporal workflow result --workflow-id credit-73
    .venv/bin/python check.py

Expect COMPLETED, result 2500, file 9900 and one row (credit-73, 2500).
Inspect http://localhost:8233 before stopping B and A with Ctrl+C.
For another clean run, use a new directory and a new server database.

3. Saved evidence in the ZIP

paused.json and completed.json are CLI history exports taken before and after
restarting the worker (temporal workflow show --workflow-id credit-73 -o json).
worker.txt is the restarted worker's stdout. The SDK logs errors to stderr.
before-restart.txt and after-restart.txt are check.py output. result.txt is
the final CLI result. IDs, timestamps and task timeouts vary across runs.
