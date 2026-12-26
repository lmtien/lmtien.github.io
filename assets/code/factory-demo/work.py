"""Compare SQLite work for both saved queries on conflict-free data."""
import sqlite3
from contextlib import closing
from factory import HERE, SCHEMA


def measure(db, sql):
    # Each callback represents approximately 1,000 SQLite VM instructions.
    blocks = 0

    def count():
        nonlocal blocks
        blocks += 1
        return 0

    db.set_progress_handler(count, 1000)
    result, = db.execute(sql).fetchone()
    db.set_progress_handler(None, 0)
    return result, blocks


if __name__ == "__main__":
    print("SQLite", sqlite3.sqlite_version)
    print("Approximate VM instructions in thousands")
    print(f'{"Rows":>6}  {"Index on request_id":<22}{"First SQL":>12}{"Second SQL":>13}')
    for size in (1000, 2000, 4000):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute(SCHEMA)
            db.executemany("INSERT INTO deliveries(request_id, cents) VALUES (?, ?)",
                           ((f"credit-{i // 2}", 2500) for i in range(size)))
            for index in ("no", "yes"):
                if index == "yes":
                    db.execute("CREATE INDEX by_id ON deliveries(request_id)")
                counts = []
                for n in (1, 2):
                    sql = (HERE / f"attempt-{n}.sql").read_text()
                    result, blocks = measure(db, sql)
                    if result != size // 2 * 2500:
                        raise ValueError(result)
                    counts.append(blocks)
                print(f"{size:6}  {index:<22}{counts[0]:12,}{counts[1]:13,}")
