"""Run the installed wheel across overlapping consumer processes and a durable loopback collector."""
from contextlib import closing, suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
import unittest
import uuid


ROOT = Path(__file__).resolve().parents[1]
WHEEL = ROOT / "packages/tokensand_pytest_checks-0.1.4.dev1-py3-none-any.whl"
PROJECT, EPOCH = str(uuid.uuid4()), str(uuid.uuid4())
ENDPOINT = "/v1/repository-checks"
TEST_FILE = "test_workflow.py"
TEST_CODE = """import os

def test_control():
    assert True

def test_result():
    assert os.environ.get("FIXTURE_RED") != "yes"
"""


class Collector(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, value):
        body = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != f"{ENDPOINT}/connection/{PROJECT}":
            return self.send_error(404)
        self.reply({"projectId": PROJECT, "connectionId": EPOCH})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        payload = json.loads(raw)
        assert self.path == ENDPOINT and self.headers["Authorization"] == "Bearer local-fixture"
        assert payload["projectId"] == PROJECT and payload["connectionId"] == EPOCH
        with closing(sqlite3.connect(self.server.store)) as db, db:
            db.execute("INSERT INTO attempts VALUES (?,?)", (payload["runId"], raw))
            db.execute("INSERT OR IGNORE INTO receipts VALUES (?,?)", (payload["runId"], raw))
            saved, = db.execute("SELECT body FROM receipts WHERE run=?", (payload["runId"],)).fetchone()
            assert saved == raw, "Retry changed the original wire body"
        self.server.committed.set()
        if self.server.delay:
            time.sleep(self.server.delay)
        self.server.release_ack.wait(8)
        # One case intentionally kills the peer after commit and before this acknowledgment.
        with suppress(BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.reply({"stored": True, "projectId": PROJECT, "runId": payload["runId"]})


class ConcurrentConsumer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadline = time.monotonic() + 44
        install = tempfile.TemporaryDirectory()
        cls.addClassCleanup(install.cleanup)
        cls.site = Path(install.name) / "site"
        cls.environment = {key: os.environ[key] for key in ("PATH", "SystemRoot", "WINDIR") if key in os.environ}
        cls.environment.update(HOME=install.name, USERPROFILE=install.name, TMPDIR=install.name,
                               TMP=install.name, TEMP=install.name, GIT_CONFIG_NOSYSTEM="1",
                               GIT_CONFIG_GLOBAL=os.devnull, PYTHONDONTWRITEBYTECODE="1",
                               PYTHONNOUSERSITE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        subprocess.run([sys.executable, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                        "install", "--no-index", "--no-deps", "--no-cache-dir", "--no-compile",
                        "--target", str(cls.site), str(WHEEL)], env=cls.environment, check=True,
                       capture_output=True, timeout=cls.remaining())
        cls.environment["PYTHONPATH"] = str(cls.site)
        check = ("from importlib.metadata import version; import tokensand_pytest, pytest; "
                 "print(tokensand_pytest.__file__); print(version('tokensand-pytest-checks'))")
        output = subprocess.check_output([sys.executable, "-B", "-c", check], env=cls.environment,
                                         cwd=install.name, text=True, timeout=cls.remaining())
        module, version = output.splitlines()
        if Path(module).resolve().parent.parent != cls.site.resolve() or version != WHEEL.name.split("-")[1]:
            raise AssertionError("Consumer did not load the intended installed wheel")

    @classmethod
    def remaining(cls):
        return max(0.01, min(12, cls.deadline - time.monotonic()))

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "--quiet", "--template=", str(self.repo)],
                       check=True, env=self.environment, timeout=self.remaining())
        (self.repo / TEST_FILE).write_text(TEST_CODE)
        self.db = self.repo / ".git/tokensand-private/repository-checks.db"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Collector)
        self.server.daemon_threads = False
        self.server.store = Path(temp.name) / "collector.db"
        with closing(sqlite3.connect(self.server.store)) as db, db:
            db.execute("CREATE TABLE attempts (run TEXT NOT NULL, body BLOB NOT NULL)")
            db.execute("CREATE TABLE receipts (run TEXT PRIMARY KEY, body BLOB NOT NULL)")
        self.server.delay = 0
        self.server.committed = Event()
        self.server.release_ack = Event()
        self.server.release_ack.set()
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.025}, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.server.release_ack.set)
        self.online = {"TOKENS_OBSERVE_API_KEY": "local-fixture",
                       "TOKENS_OBSERVE_INGEST_URL": f"http://127.0.0.1:{self.server.server_port}/v1/events"}
        self.assertEqual(self.finish(self.cli("connect", PROJECT, TEST_FILE, "--queue-offline")), "connected")

    def process(self, args, env):
        p = subprocess.Popen([sys.executable, "-B", *args], cwd=self.repo,
                             env={**self.environment, **env}, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True)
        def reap():
            if p.poll() is None:
                p.kill()
                p.communicate(timeout=3)
            if p.stdout is not None and not p.stdout.closed:
                p.stdout.close()
        self.addCleanup(reap)
        return p

    def cli(self, *args, entered=None):
        if entered is None:
            return self.process(["-m", "tokensand_pytest", *args], self.online)
        # Synchronize on CLI entry, rather than assuming a spawned Python has completed its imports.
        entry = ("import sys; from pathlib import Path; from tokensand_pytest.__main__ import main; "
                 "Path(sys.argv[1]).touch(); raise SystemExit(main(sys.argv[2:]))")
        return self.process(["-c", entry, str(entered), *args], self.online)

    def finish(self, process, code=0):
        output, _ = process.communicate(timeout=self.remaining())
        self.assertEqual(process.returncode, code, output)
        return output.strip()

    def native(self, *, red=False):
        # No endpoint or key reaches this process, so even a misbehaving reporter cannot deliver to the fixture.
        p = self.process(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p",
                          "tokensand_pytest.plugin", TEST_FILE], {"FIXTURE_RED": "yes" if red else "no"})
        output = self.finish(p, int(red))
        self.assertIn("1 failed, 1 passed" if red else "2 passed", output)
        report = re.search(r"private check ([a-f0-9-]{36}): (.+?) \((\d+) passed, (\d+) failed\)", output)
        self.assertIsNotNone(report, output)
        self.assertEqual(report[2], "queued", output)
        return report[1]

    def rows(self):
        with closing(sqlite3.connect(self.db)) as db:
            return dict((run, (completed, passed, failed)) for run, completed, passed, failed in
                        db.execute("SELECT run,completed,passed,failed FROM pending"))

    def received(self, table="receipts"):
        with closing(sqlite3.connect(self.server.store)) as db:
            return db.execute("SELECT run,body FROM " + table + " ORDER BY rowid").fetchall()

    def active_sync(self, *, hold=False, delay=0):
        self.server.delay = delay
        self.server.committed.clear()
        if hold:
            self.server.release_ack.clear()
        p = self.cli("sync")
        self.assertTrue(self.server.committed.wait(min(3, self.remaining())), "Sync did not commit a receipt")
        return p

    def wait_for_entry(self, path):
        until = time.monotonic() + min(2, self.remaining())
        while not path.exists() and time.monotonic() < until:
            time.sleep(0.01)
        self.assertTrue(path.exists(), "The overlapping process did not reach the CLI entry")

    def test_native_run_persists_during_three_slow_acknowledgments(self):
        original = [self.native() for _ in range(3)]
        sender = self.active_sync(delay=2.15)
        reconnect = self.cli("connect", PROJECT, TEST_FILE, "--queue-offline")
        new = self.native(red=True)
        self.assertIsNone(sender.poll(), "New run waited for the whole HTTP batch")
        completed, passed, failed = self.rows()[new]
        self.assertEqual((passed, failed), (1, 1))
        self.assertEqual(self.finish(reconnect, code=1), "delivery in progress; retry connect")
        status, _ = sender.communicate(timeout=self.remaining())
        # A sender that already chose its batch can truthfully leave the fourth row queued.
        self.assertIn((sender.returncode, status.strip()), ((0, "delivered"), (1, "queued")))
        self.server.delay = 0
        # The first sender may have included this new receipt in its batch.
        self.assertIn(self.finish(self.cli("sync")), ("delivered", "nothing pending"))
        self.assertEqual(self.rows(), {})
        self.assertCountEqual([run for run, _ in self.received("attempts")], [*original, new])
        received = json.loads(dict(self.received())[new])
        self.assertEqual((received["completedAtMs"], received["passed"], received["failed"]), (completed, 1, 1))

    def test_concurrent_sync_does_not_duplicate_or_ack_prematurely(self):
        run = self.native()
        sender = self.active_sync(hold=True)
        marker = self.repo / "second-sync-entered"
        other = self.cli("sync", entered=marker)
        self.wait_for_entry(marker)
        try:
            premature, _ = other.communicate(timeout=0.2)
        except subprocess.TimeoutExpired:
            premature = None
        if premature is not None:
            self.assertNotIn(premature.strip(), ("delivered", "nothing pending"), premature)
            self.assertRegex(premature.lower(), r"queued|in progress|busy")
        self.server.release_ack.set()
        self.finish(sender)
        output, _ = other.communicate(timeout=self.remaining())
        self.assertNotEqual(output.strip(), "delivered")
        self.assertRegex(output.lower(), r"nothing pending|queued|in progress|busy")
        self.assertEqual([r for r, _ in self.received("attempts")], [run])
        self.assertEqual(self.rows(), {})

    def test_successful_disconnect_fences_a_send_awaiting_ack(self):
        run = self.native()
        sender = self.active_sync(hold=True)
        marker = self.repo / "disconnect-entered"
        disconnect = self.cli("disconnect", entered=marker)
        self.wait_for_entry(marker)
        with self.assertRaises(subprocess.TimeoutExpired, msg="Disconnect returned before the pending acknowledgment"):
            disconnect.wait(timeout=0.2)
        self.server.release_ack.set()
        self.assertEqual(self.finish(sender), "delivered")
        self.assertEqual(self.finish(disconnect), "disconnected")
        self.assertEqual(self.finish(self.cli("sync")), "disconnected")
        silent = self.process(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p",
                               "tokensand_pytest.plugin", TEST_FILE], self.online)
        self.assertNotIn("private check", self.finish(silent))
        with closing(sqlite3.connect(self.db)) as db:
            for table in ("connection", "pytest_selection", "pending"):
                self.assertEqual(db.execute("SELECT count(*) FROM " + table).fetchone(), (0,))
        self.assertEqual([r for r, _ in self.received("attempts")], [run])

    def test_killed_sender_releases_gate_and_retries_original_wire(self):
        run = self.native(red=True)
        before = self.rows()
        sender = self.active_sync(hold=True)
        sender.kill()
        sender.communicate(timeout=self.remaining())
        self.assertNotEqual(sender.returncode, 0)
        self.assertEqual(self.rows(), before)
        self.server.release_ack.set()
        self.assertEqual(self.finish(self.cli("sync")), "delivered")
        self.assertEqual(self.finish(self.cli("sync")), "nothing pending")
        attempts = self.received("attempts")
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0], attempts[1])
        self.assertEqual([r for r, _ in self.received()], [run])
        self.assertEqual(self.rows(), {})


if __name__ == "__main__":
    unittest.main()
