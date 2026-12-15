import sqlite3
from contextlib import closing
from pathlib import Path

print("amount.txt:", Path("amount.txt").read_text().strip())
if not Path("credits.db").exists():
    print("No credits.db yet")
else:
    with closing(sqlite3.connect("file:credits.db?mode=ro", uri=True)) as db:
        for request_id, cents in db.execute("SELECT request_id, cents FROM credits"):
            print(request_id, cents)
