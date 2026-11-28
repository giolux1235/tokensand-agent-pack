"""Exact standalone + installed pytest consumers; no external requests or credentials."""
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sqlite3
import subprocess
import time
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[1]
STANDALONE = ROOT / "packages/tokensand_repo_checks-v2.py"
OLD_WHEEL = ROOT / "packages/tokensand_pytest_checks-0.1.3-py3-none-any.whl"
spec = spec_from_file_location("concurrent_fixture", ROOT / "tests/pytest-concurrency.test.py")
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)


class MixedConsumers(unittest.TestCase):
    setUp = fixture.ConcurrentConsumer.setUp
    process = fixture.ConcurrentConsumer.process
    cli = fixture.ConcurrentConsumer.cli
    finish = fixture.ConcurrentConsumer.finish
    native = fixture.ConcurrentConsumer.native
    rows = fixture.ConcurrentConsumer.rows
    received = fixture.ConcurrentConsumer.received
    wait_for_entry = fixture.ConcurrentConsumer.wait_for_entry

    @classmethod
    def setUpClass(cls):
        fixture.ConcurrentConsumer.setUpClass.__func__(cls)
        cls.deadline = time.monotonic() + 65

    remaining = classmethod(fixture.ConcurrentConsumer.remaining.__func__)

    def standalone(self, *args):
        return self.process([str(STANDALONE), *args], self.online)

    def generation(self):
        with closing(sqlite3.connect(self.db)) as db:
            return db.execute("SELECT token FROM delivery_consent").fetchone()[0]

    def test_omitted_queue_flag_preserves_only_same_active_consent(self):
        run = self.native(red=True)
        before, token = self.rows(), self.generation()
        self.assertEqual(self.finish(self.standalone("connect", fixture.PROJECT)), "connected")
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.generation(), token)
        self.assertEqual(self.finish(self.standalone("connect", fixture.PROJECT, "--no-queue-offline")), "connected")
        self.assertEqual(self.rows(), {})
        self.assertNotEqual(self.generation(), token)
        self.assertEqual(self.finish(self.standalone("disconnect")), "disconnected")
        self.assertEqual(self.finish(self.standalone("connect", fixture.PROJECT)), "connected")
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT offline FROM connection").fetchone(), (0,))
        self.assertNotIn(run, dict(self.received()))

    def test_same_binding_disconnect_reconnect_fences_pre_delivery_run(self):
        # Pause after the queue transaction commits, before acquiring the delivery
        # gate. The report must not adopt a later consent with identical fields.
        for offline in (False, True):
            with self.subTest(offline=offline):
                option = "--queue-offline" if offline else "--no-queue-offline"
                self.finish(self.standalone("connect", fixture.PROJECT, option))
                token = self.generation()
                entered, resume = self.repo / f"entered-{offline}", self.repo / f"resume-{offline}"
                run = str(uuid.uuid4())
                code = '''import importlib.util,sys,time
from contextlib import contextmanager
from pathlib import Path
spec=importlib.util.spec_from_file_location("standalone",sys.argv[1]); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
gate=m._delivery_gate
@contextmanager
def pause(db,**kwargs):
    Path(sys.argv[2]).touch()
    deadline=time.monotonic()+8
    while not Path(sys.argv[3]).exists():
        if time.monotonic()>deadline: raise RuntimeError("fixture resume missing")
        time.sleep(.01)
    with gate(db,**kwargs) as acquired: yield acquired
m._delivery_gate=pause
print(m.report_checks({"original":False},run_id=sys.argv[4]))
'''
                pending = self.process(["-c", code, str(STANDALONE), str(entered), str(resume), run], self.online)
                self.wait_for_entry(entered)
                self.finish(self.standalone("disconnect"))
                self.finish(self.standalone("connect", fixture.PROJECT, option))
                self.assertNotEqual(self.generation(), token)
                resume.touch()
                self.assertEqual(self.finish(pending), "disconnected")
                self.assertEqual(self.rows(), {})
                self.assertEqual(self.received("attempts"), [])

    def test_changed_server_connection_does_not_inherit_queue_permission(self):
        self.native(red=True)
        token, previous = self.generation(), fixture.EPOCH
        fixture.EPOCH = str(uuid.uuid4())
        try:
            self.assertEqual(self.finish(self.standalone("connect", fixture.PROJECT)), "connected")
            self.assertEqual(self.rows(), {})
            self.assertNotEqual(self.generation(), token)
            with closing(sqlite3.connect(self.db)) as db:
                self.assertEqual(db.execute("SELECT epoch,offline FROM connection").fetchone(), (fixture.EPOCH, 0))
                self.assertEqual(db.execute("SELECT count(*) FROM pytest_selection").fetchone(), (0,))
            self.assertEqual(self.received("attempts"), [])
        finally:
            fixture.EPOCH = previous

    def test_standalone_sync_does_not_block_native_count_persistence(self):
        original = [self.native() for _ in range(3)]
        self.server.delay = 2.15
        self.server.committed.clear()
        sender = self.standalone("sync")
        self.assertTrue(self.server.committed.wait(3))
        run = self.native(red=True)
        self.assertIsNone(sender.poll())
        completed, passed, failed = self.rows()[run]
        self.assertEqual((passed, failed), (1, 1))
        self.assertEqual(self.finish(sender, code=1), "queued")
        self.server.delay = 0
        self.assertEqual(self.finish(self.cli("sync")), "delivered")
        self.assertEqual(self.rows(), {})
        self.assertCountEqual([r for r, _ in self.received("attempts")], [*original, run])
        saved = json.loads(dict(self.received())[run])
        self.assertEqual((saved["completedAtMs"], saved["passed"], saved["failed"]), (completed, 1, 1))

    def test_killed_standalone_sender_retries_identical_body_through_pytest(self):
        run = self.native(red=True)
        before = self.rows()
        self.server.release_ack.clear()
        self.server.committed.clear()
        sender = self.standalone("sync")
        self.assertTrue(self.server.committed.wait(3))
        sender.kill()
        sender.communicate(timeout=self.remaining())
        self.assertEqual(self.rows(), before)
        self.server.release_ack.set()
        self.assertEqual(self.finish(self.cli("sync")), "delivered")
        self.assertEqual(self.finish(self.standalone("sync")), "nothing pending")
        attempts = self.received("attempts")
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0], attempts[1])
        self.assertEqual([r for r, _ in self.received()], [run])

    def test_published_013_queue_upgrades_without_rewriting_receipt_or_selection(self):
        self.finish(self.cli("disconnect"))
        with closing(sqlite3.connect(self.db)) as db, db:
            for trigger in ("erase_delivery_consent", "change_delivery_consent", "update_delivery_consent"):
                db.execute("DROP TRIGGER " + trigger)
            db.execute("DROP TABLE delivery_consent")
        legacy = {**self.online, "PYTHONPATH": str(OLD_WHEEL)}
        self.assertEqual(self.finish(self.process(["-m", "tokensand_pytest", "connect", fixture.PROJECT,
                         fixture.TEST_FILE, "--queue-offline"], legacy)), "connected")
        old = self.process(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "tokensand_pytest.plugin", fixture.TEST_FILE],
                           {"PYTHONPATH": str(OLD_WHEEL), "FIXTURE_RED": "yes"})
        self.assertIn("queued (1 passed, 1 failed)", self.finish(old, code=1))
        before = self.rows()
        with closing(sqlite3.connect(self.db)) as db:
            selected = db.execute("SELECT * FROM pytest_selection").fetchone()
        self.assertEqual(self.finish(self.standalone("sync")), "delivered")
        self.assertEqual(self.finish(self.cli("sync")), "nothing pending")
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT * FROM pytest_selection").fetchone(), selected)
        run, (completed, passed, failed) = next(iter(before.items()))
        saved = json.loads(dict(self.received())[run])
        self.assertEqual((saved["completedAtMs"], saved["passed"], saved["failed"]), (completed, passed, failed))
        self.assertEqual(len(self.received("attempts")), 1)

    def test_legacy_disconnect_also_revokes_new_local_generation(self):
        self.native()
        token = self.generation()
        legacy = {**self.online, "PYTHONPATH": str(OLD_WHEEL)}
        self.assertEqual(self.finish(self.process(["-m", "tokensand_pytest", "disconnect"], legacy)), "disconnected")
        self.assertEqual(self.rows(), {})
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM delivery_consent").fetchone(), (0,))
        self.finish(self.process(["-m", "tokensand_pytest", "connect", fixture.PROJECT,
                                 fixture.TEST_FILE, "--queue-offline"], legacy))
        self.assertEqual(self.finish(self.standalone("sync")), "nothing pending")
        self.assertNotEqual(self.generation(), token)

    def test_active_native_run_cannot_adopt_same_binding_reconnection(self):
        self.native(red=True)
        entered, resume = self.repo / "native-entered", self.repo / "native-resume"
        (self.repo / fixture.TEST_FILE).write_text('''import os,time
from pathlib import Path
def test_control():
    if os.environ.get("HOLD_NATIVE") == "yes":
        Path("native-entered").touch()
        deadline=time.monotonic()+8
        while not Path("native-resume").exists():
            assert time.monotonic()<deadline
            time.sleep(.01)
    assert True
def test_failure():
    assert 1 == 2
''')
        active = self.process(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p",
                               "tokensand_pytest.plugin", fixture.TEST_FILE], {**self.online, "HOLD_NATIVE": "yes"})
        self.wait_for_entry(entered)
        token = self.generation()
        self.finish(self.standalone("disconnect"))
        self.finish(self.cli("connect", fixture.PROJECT, fixture.TEST_FILE, "--queue-offline"))
        self.assertNotEqual(self.generation(), token)
        resume.touch()
        output = self.finish(active, code=1)
        self.assertIn("1 failed, 1 passed", output)
        self.assertIn("disconnected (1 passed, 1 failed)", output)
        self.assertEqual(self.rows(), {})
        self.assertEqual(self.received("attempts"), [])
        fresh = self.process(["-m", "pytest", "-q", "-p", "no:cacheprovider", "-p",
                              "tokensand_pytest.plugin", fixture.TEST_FILE], self.online)
        self.assertIn("delivered (1 passed, 1 failed)", self.finish(fresh, code=1))
        self.assertEqual(len(self.received("attempts")), 1)


if __name__ == "__main__":
    unittest.main()
