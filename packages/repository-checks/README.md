# Standalone repository count reporter

`python3 packages/repository-checks/build.py` creates `packages/tokensand_repo_checks-v2.py` from the exact pytest transport plus `cli.py`. The Vitest package embeds the same transport with only its private queue directory, in-memory credential access and restricted Git environment changed by its existing builder. No third-party Python runtime dependency is required.

The standalone keeps the existing `report_checks(scores, run_id=...)`, `connect`, `sync` and `disconnect` interface. Build the same bytes at an explicit destination with `python3 packages/repository-checks/build.py OUTPUT.py`. The website's unversioned download and v2 download must match this artifact exactly.

This reconciles the overlapping-delivery repair from Agent Pack `705bbc13d4572e90ae6c25566996bcd10b5bbf75` with the omitted-queue-option behavior proposed in website PR603 (`817eee92940d4c760cd6ff5701e06baa2909cb00`). A repeated connect preserves pending counts only for the same active endpoint, app and server connection. An omitted flag does not opt a new connection into disk storage. Explicit `--no-queue-offline` discards the pending queue; disconnect additionally withdraws the connection and native workflow selection.

The delivery lock is a separate private SQLite file, held only by a sender or a connection change. Count persistence uses short transactions in the existing queue database. A backward-compatible additional local consent table distinguishes a withdrawn connection from a later connection with identical server fields. SQLite triggers observe INSERT, UPDATE and DELETE performed by older clients. Neither the original connection/pending columns nor the HTTP receipt schema changes. There is no server migration or background worker.

Run the focused installed-consumer checks with a Python environment already containing pytest and pip:

```sh
python3 packages/pytest-checks/build.py
python3 packages/repository-checks/build.py
python3 tests/repository-mixed-consumers.test.py -v
python3 tests/pytest-concurrency.test.py -v
```

The mixed-consumer tests use only an ephemeral loopback collector and synthetic credentials. They cover acknowledgment loss after collector commit, sender termination, parallel standalone/pytest use, exact 0.1.3 queue upgrade, repeated connect, legacy disconnect, and ongoing work across same-binding disconnect/reconnect. Native pass/fail exits remain independent of delivery status. Install all coordinated updates and stop old senders before concurrent use: an unmodified old process still holds its old queue lock across HTTP.

The standalone API captures connection consent when `report_checks` begins, not when arbitrary caller code began computing its scores. Native pytest and Vitest adapters separately capture their selected workflow token at run start. Queue capacity remains 256, expiry seven days on next use, and each sync drains at most eight rows. A full queue reports the unsaved run explicitly. Counts are private application receipts, not verified product activation or external adoption.
