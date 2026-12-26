"""A two-attempt SQLite exercise. Offline by default. Python 3.9+."""
import argparse
from itertools import product
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time

HERE = Path(__file__).resolve().parent
SCHEMA = """CREATE TABLE deliveries (
  seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL, cents INTEGER NOT NULL
);"""
TICKET = f"""Write one read-only SQLite SELECT for a store credit report for
one customer in one store. The database has only this table:
{SCHEMA}
seq increases with delivery order. Sum the credits in cents. Retries
happen, so count each request_id once. Return one row with one integer.
Examples in delivery order (request_id, cents):
  [] -> 0
  [(a, 2500), (a, 2500)] -> 2500
  [(a, 2500), (b, 2500)] -> 5000
Use only the prompt. Do not use tools. Return only SQL, no Markdown."""
POLICY = """Additional business rule: if the same request_id has more than
one distinct amount, exclude that entire ID from this report until someone
reviews it. Still include all other valid IDs. Keep the original examples."""

original = ("credit-73", 2500)
changed = ("credit-73", 9900)
other = ("credit-74", 2500)
EXAMPLES = [("empty table", []), ("same ID, same amount", [original] * 2),
            ("two IDs, same amount", [original, other])]
PRIVATE = [("same ID, $25 then $99", [original, changed]),
           ("conflict plus valid ID", [changed, other, original, changed])]


def expected(rows):
    amounts = {}
    for key, cents in rows:
        amounts.setdefault(key, set()).add(cents)
    return sum(next(iter(group)) for group in amounts.values() if len(group) == 1)


def generate(binary, prompt):
    # Keep the ticket separate from this script and the fixtures.
    with tempfile.TemporaryDirectory() as folder:
        answer = Path(folder) / "answer.sql"
        command = [str(binary.resolve()), "exec", "--ignore-user-config",
                   "--ephemeral", "--skip-git-repo-check", "--sandbox",
                   "read-only", "--json", "-o", str(answer), "-"]
        result = subprocess.run(command, input=prompt, cwd=folder, text=True,
                                capture_output=True, timeout=180)
        if result.returncode or not answer.exists():
            raise SystemExit("Codex failed. Check login and model access.\n"
                             + (result.stderr or result.stdout)[-500:])
        return answer.read_text().strip()


def allow_reads(action, name, column, db_name, source):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and name == "deliveries":
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def check(sql, rows):
    # Tiny synthetic databases only. These limits are not a security sandbox.
    db = sqlite3.connect(":memory:")
    try:
        db.execute(SCHEMA)
        db.executemany("INSERT INTO deliveries(request_id, cents) VALUES (?, ?)", rows)
        db.set_authorizer(allow_reads)
        db.set_progress_handler(lambda: 1, 100_000)
        result = db.execute(sql).fetchmany(2)
        if len(result) != 1 or len(result[0]) != 1 or type(result[0][0]) is not int:
            raise ValueError("Expected one integer")
        return result[0][0]
    finally:
        db.close()


def evaluate(sql):
    print(f'  {"Test":<27}{"Expected":>10}{"Actual":>10}')
    passed = True
    for label, tests in [("On the ticket", EXAMPLES), ("Held back", PRIVATE)]:
        print(label)
        for name, rows in tests:
            actual, target = check(sql, rows), expected(rows)
            status = "PASS" if actual == target else "FAIL"
            print(f"  {name:<27}{target:>10}{actual:>10}   {status}")
            passed &= actual == target
    events = [original, changed, other, ("credit-74", 9900)]
    cases = [rows for size in range(5) for rows in product(events, repeat=size)]
    hits = sum(check(sql, rows) == expected(rows) for rows in cases)
    print(f"All sequences of 0 to 4 events: {hits}/{len(cases)} matched")
    return passed and hits == len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", type=Path, metavar="CODEX", help="path to a signed-in Codex CLI")
    args = parser.parse_args()
    if args.live:
        print(subprocess.check_output([str(args.live.resolve()), "--version"], text=True).strip())
    else:
        print("Offline replay of the saved SQL")
    print("SQLite", sqlite3.sqlite_version)
    prompt = TICKET
    for attempt in (1, 2):
        print(f"\nAttempt {attempt}", flush=True)
        if args.live:
            start = time.monotonic()
            sql = generate(args.live, prompt)
            print(f"Model call: {time.monotonic() - start:.1f}s")
            print(sql)
        else:
            sql = (HERE / f"attempt-{attempt}.sql").read_text().strip()
        if evaluate(sql):
            print("Ready for review. No data changed outside the test databases.")
            return
        if attempt == 1:
            print("Stopped. Adding the prewritten conflict rule to the ticket.")
            prompt = TICKET + "\n" + POLICY
    raise SystemExit("Stopped after two attempts. Review the ticket and query.")


if __name__ == "__main__":
    main()
