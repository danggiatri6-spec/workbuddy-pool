import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from buddypool.account_reconciler import reconcile_accounts_file
from buddypool.quark_registry import SharedQuarkRegistry


class AccountReconcilerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.registry = SharedQuarkRegistry(self.root / "registry.db")
        self.accounts_file = self.root / "accounts.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_reconcile_registers_only_ids_and_queues_new_accounts(self):
        self.registry.connect_shared_quark("one-shared-quark")
        self.accounts_file.write_text(json.dumps([
            {"id": "wb-a", "uid": "user-a", "access_token": "SECRET-A"},
            {"id": "wb-b", "uid": "user-b", "refresh_token": "SECRET-B"},
            {"id": "wb-a", "access_token": "SECRET-DUPLICATE"},
            {"uid": "no-stable-id", "access_token": "SECRET-C"},
        ]), encoding="utf-8")

        result = reconcile_accounts_file(self.accounts_file, self.registry)
        self.assertEqual(result.discovered, 2)
        self.assertEqual(result.queued, 2)
        self.assertEqual({job.workbuddy_account_id for job in self.registry.list_jobs()},
                         {"wb-a", "wb-b"})

        conn = sqlite3.connect(self.root / "registry.db")
        try:
            stored = " ".join(str(row) for row in conn.execute(
                "SELECT * FROM workbuddy_account_bindings"
            ).fetchall())
            self.assertNotIn("SECRET", stored)
            self.assertNotIn("user-a", stored)
        finally:
            conn.close()

    def test_reconcile_is_idempotent_for_completed_accounts(self):
        self.registry.connect_shared_quark("one-shared-quark")
        self.accounts_file.write_text(json.dumps([{"id": "wb-a"}]), encoding="utf-8")
        reconcile_accounts_file(self.accounts_file, self.registry)
        job = self.registry.list_jobs("queued")[0]
        for status in ("downloading", "verifying", "applying", "available"):
            self.registry.transition_job(job.job_id, status)

        result = reconcile_accounts_file(self.accounts_file, self.registry)
        self.assertEqual(result.queued, 0)
        self.assertEqual(len(self.registry.list_jobs()), 1)

    def test_reconcile_waits_for_shared_quark_authorization(self):
        self.accounts_file.write_text(json.dumps([{"id": "wb-a"}]), encoding="utf-8")
        result = reconcile_accounts_file(self.accounts_file, self.registry)
        self.assertEqual(result.awaiting_quark_auth, 1)
        self.assertEqual(self.registry.list_jobs(), [])

    def test_invalid_account_index_fails_closed(self):
        self.accounts_file.write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            reconcile_accounts_file(self.accounts_file, self.registry)


if __name__ == "__main__":
    unittest.main()
