import json
import tempfile
import unittest
from pathlib import Path

from buddypool.account_watch import AccountFileWatcher
from buddypool.quark_registry import SharedQuarkRegistry


class AccountFileWatcherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.accounts = self.root / "accounts.json"
        self.accounts.write_text(json.dumps([{"id": "wb-a"}]), encoding="utf-8")
        self.registry = SharedQuarkRegistry(self.root / "registry.db")
        self.registry.connect_shared_quark("shared-quark")

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_account_is_queued_on_next_poll(self):
        watcher = AccountFileWatcher(self.accounts, self.registry)
        first = watcher.poll_once()
        self.assertEqual(first.result.discovered, 1)
        self.assertEqual(len(self.registry.list_jobs("queued")), 1)

        self.accounts.write_text(
            json.dumps([{"id": "wb-a"}, {"id": "wb-b"}]), encoding="utf-8"
        )
        second = watcher.poll_once()
        self.assertEqual(second.result.discovered, 2)
        jobs = self.registry.list_jobs("queued")
        self.assertEqual({job.workbuddy_account_id for job in jobs}, {"wb-a", "wb-b"})

    def test_repeated_full_scan_is_idempotent(self):
        watcher = AccountFileWatcher(self.accounts, self.registry)
        watcher.poll_once()
        watcher.poll_once()
        self.assertEqual(len(self.registry.list_jobs()), 1)

    def test_account_removed_from_index_does_not_delete_backup_binding(self):
        watcher = AccountFileWatcher(self.accounts, self.registry)
        watcher.poll_once()
        self.accounts.write_text("[]", encoding="utf-8")
        watcher.poll_once()
        self.assertEqual(len(self.registry.list_bindings()), 1)
        self.assertEqual(len(self.registry.list_jobs()), 1)

    def test_corrupt_transient_write_can_be_retried(self):
        watcher = AccountFileWatcher(self.accounts, self.registry)
        self.accounts.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            watcher.poll_once()
        self.accounts.write_text(json.dumps([{"id": "wb-a"}, {"id": "wb-b"}]), encoding="utf-8")
        watcher.poll_once()
        self.assertEqual(len(self.registry.list_jobs("queued")), 2)


if __name__ == "__main__":
    unittest.main()
