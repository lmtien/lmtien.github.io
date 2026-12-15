import sqlite3
from contextlib import closing
from pathlib import Path

from temporalio import activity
from temporalio.exceptions import ApplicationError


@activity.defn
def read_amount() -> int:
    cents = int(Path("amount.txt").read_text())
    if cents <= 0:
        raise ApplicationError("Expected a positive amount", non_retryable=True)
    print(f"read_amount: {cents}", flush=True)
    return cents


@activity.defn
def post_credit(request_id: str, cents: int) -> int:
    with closing(sqlite3.connect("credits.db")) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS credits (
                request_id TEXT PRIMARY KEY, cents INTEGER NOT NULL
            )
        """)
        change = db.execute("""
            INSERT INTO credits VALUES (?, ?)
            ON CONFLICT(request_id) DO NOTHING
        """, (request_id, cents))
        saved, = db.execute(
            "SELECT cents FROM credits WHERE request_id = ?", (request_id,)
        ).fetchone()
        if saved != cents:
            raise ApplicationError("Request ID reused with a different amount",
                                   non_retryable=True)

    # The transaction has committed. Force a retry to test duplicate writes.
    attempt = activity.info().attempt
    print(f"post_credit: attempt={attempt} inserted={change.rowcount}", flush=True)
    if attempt == 1:
        raise ApplicationError("Demo failure after commit")
    return saved
