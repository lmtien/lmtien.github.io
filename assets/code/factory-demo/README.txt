Which credits count?

Unzip the archive and open a terminal in factory-demo. Use Python 3.9+
with sqlite3. The three offline commands use only the standard library.

    python3 factory.py
    python3 compare.py
    python3 work.py

factory.py runs the two saved queries. The two FAIL lines on attempt 1
are expected. The second query should pass. compare.py changes the rule
used for scoring without calling the model. The two rules are alternatives.
Both use a single customer and store. All data is synthetic.

work.py uses only agreement cases. It samples SQLite's virtual machine
every 1,000 instructions. Expect counts to vary by version and build.
It excludes populating the table and building the index. work.txt contains
my results. This is a work estimate, not a timing benchmark.

Optional live run (macOS or Linux)

Use a disposable environment. You need Node.js, npm, an internet connection
and a Codex login. The live command sends the synthetic ticket to a hosted
model and consumes account usage. It never needs a real database.

    npm install --prefix ./tools --ignore-scripts @openai/codex@0.163.0
    ./tools/node_modules/.bin/codex login
    python3 factory.py --live ./tools/node_modules/.bin/codex

Each attempt starts a new Codex process in a fresh temporary directory.
The prompt asks for plain SQL with no tools. The CLI runs in read-only
mode. The Python process executes the response in a fresh in-memory SQLite
database per case. It restricts SQL operations and limits VM work on these
tiny inputs. This is not a sandbox for arbitrary untrusted code or data.
Do not point it at other databases or feed it outside tickets.

The scripts never push, deploy, issue credit, or overwrite the sample SQL.
The CLI picks its default model. Output can change. If the first query
already passes, there is no second call. A malformed response or CLI
failure stops the experiment. live.txt is the original runner output.

To inspect the four-row case, create a scratch SQLite database and run
the following SQL, then run attempt-1.sql and attempt-2.sql separately.

    CREATE TABLE deliveries (
        seq INTEGER PRIMARY KEY, request_id TEXT NOT NULL, cents INTEGER NOT NULL
    );
    INSERT INTO deliveries VALUES
        (1, 'credit-73', 9900),
        (2, 'credit-74', 2500),
        (3, 'credit-73', 2500),
        (4, 'credit-73', 9900);

Expected totals in cents are 12400 and 2500. For the browser screenshots
I opened the database with Datasette 0.65.4 and ran each query separately.
