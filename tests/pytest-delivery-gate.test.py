"""Check the delivery gate's Python 3.10 error fallback without masking storage failures."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch


WHEEL = Path(__file__).resolve().parents[1] / "packages/tokensand_pytest_checks-0.1.4.dev1-py3-none-any.whl"
sys.path.insert(0, str(WHEEL))
from tokensand_pytest import reporter


class FailingGate:
    def __init__(self, error):
        self.error = error
        self.closed = False

    def execute(self, query):
        if query != "BEGIN IMMEDIATE":
            raise AssertionError(query)
        raise self.error

    def close(self):
        self.closed = True


class DeliveryGate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.db = sqlite3.connect(self.directory / "repository-checks.db")
        self.addCleanup(self.db.close)

    def test_python310_busy_errors_without_result_codes_are_nonblocking(self):
        # Manually constructed sqlite errors have no sqlite_errorcode attribute,
        # matching Python 3.10's exception interface on newer interpreters.
        for message in ("database is locked", "database table is locked"):
            with self.subTest(message=message):
                error = sqlite3.OperationalError(message)
                self.assertFalse(hasattr(error, "sqlite_errorcode"))
                gate = FailingGate(error)
                with patch.object(reporter.sqlite3, "connect", return_value=gate):
                    with reporter._delivery_gate(self.db) as acquired:
                        self.assertFalse(acquired)
                self.assertTrue(gate.closed)

    def test_storage_failures_propagate_and_close_the_gate(self):
        for message in ("disk I/O error", "unable to open database file", "database disk image is malformed"):
            with self.subTest(message=message):
                error = sqlite3.OperationalError(message)
                gate = FailingGate(error)
                with patch.object(reporter.sqlite3, "connect", return_value=gate):
                    with self.assertRaises(sqlite3.OperationalError) as raised:
                        with reporter._delivery_gate(self.db):
                            self.fail("Storage failure was presented as ordinary contention")
                self.assertIs(raised.exception, error)
                self.assertTrue(gate.closed)

    def test_native_gate_is_private_and_reusable_after_release(self):
        path = self.directory / "repository-delivery.db"
        with reporter._delivery_gate(self.db) as acquired:
            self.assertTrue(acquired)
            if os.name != "nt":
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with closing(sqlite3.connect(path, timeout=0)) as other:
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute("BEGIN IMMEDIATE")
        self.assertTrue(path.is_file(), "The lock inode must survive release")
        with reporter._delivery_gate(self.db) as acquired:
            self.assertTrue(acquired)


if __name__ == "__main__":
    unittest.main()
