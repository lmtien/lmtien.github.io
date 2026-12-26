"""Replay both saved queries against two possible business policies."""
from itertools import product

from factory import HERE, original, changed, other, expected, check


def first_delivery(rows):
    credits = {}
    for key, cents in rows:
        credits.setdefault(key, cents)
    return sum(credits.values())


if __name__ == "__main__":
    events = [original, changed, other, ("credit-74", 9900)]
    cases = [rows for size in range(5) for rows in product(events, repeat=size)]
    print(f'{"Saved SQL":<16}{"First delivery wins":>21}{"Hold conflicts":>20}')
    for attempt in (1, 2):
        filename = f"attempt-{attempt}.sql"
        sql = (HERE / filename).read_text()
        results = [check(sql, rows) for rows in cases]
        scores = []
        for rule in (first_delivery, expected):
            hits = sum(actual == rule(rows) for rows, actual in zip(cases, results))
            scores.append(f"{hits}/{len(cases)}")
        print(f"{filename:<16}{scores[0]:>21}{scores[1]:>20}")
