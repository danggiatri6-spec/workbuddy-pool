import tempfile
import unittest
from pathlib import Path

from buddypool.sync_engine import SessionSnapshot, SessionSyncEngine


def snap(payload, title="Example"):
    return SessionSnapshot(
        account_id="acct-a",
        provider_session_id="session-1",
        title=title,
        updated_at="2026-12-19T09:00:00Z",
        source_locator="local://fixture/session-1",
        payload=payload,
    )


class SyncEngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = SessionSyncEngine(Path(self.tmp.name) / "pool.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_import_and_checkpoint(self):
        result = self.engine.ingest("source-a", [snap({"messages": ["hi"]})], "cursor-1")
        self.assertEqual((result.imported, result.updated, result.unchanged), (1, 0, 0))
        self.assertEqual(self.engine.get_checkpoint("source-a"), "cursor-1")
        self.assertEqual(len(self.engine.list_sessions("acct-a")), 1)

    def test_same_payload_is_idempotent(self):
        item = snap({"messages": ["hi"]})
        self.engine.ingest("source-a", [item], "cursor-1")
        result = self.engine.ingest("source-a", [item], "cursor-2")
        self.assertEqual((result.imported, result.updated, result.unchanged), (0, 0, 1))
        self.assertEqual(self.engine.get_checkpoint("source-a"), "cursor-2")
        self.assertEqual(len(self.engine.list_sessions()), 1)

    def test_changed_payload_updates_existing_record(self):
        self.engine.ingest("source-a", [snap({"messages": ["hi"]})], "cursor-1")
        result = self.engine.ingest("source-a", [snap({"messages": ["hi", "there"]})], "cursor-2")
        self.assertEqual((result.imported, result.updated, result.unchanged), (0, 1, 0))
        self.assertEqual(len(self.engine.list_sessions()), 1)

    def test_account_scope_keeps_same_provider_id_separate(self):
        a = snap({"messages": ["A"]})
        b = SessionSnapshot("acct-b", "session-1", "B", a.updated_at,
                            "local://fixture/b", {"messages": ["B"]})
        self.engine.ingest("source-a", [a, b], "cursor-1")
        self.assertEqual(len(self.engine.list_sessions()), 2)


if __name__ == "__main__":
    unittest.main()
