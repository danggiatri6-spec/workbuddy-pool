import hashlib
import tempfile
import unittest
from pathlib import Path

from buddypool.quark_registry import SharedQuarkRegistry
from buddypool.shared_sessions import SharedSessionService


class FakeEncryptedPayloadStore:
    """Test adapter only; production encryption is supplied by a real adapter."""

    def __init__(self):
        self.payloads = {}
        self.put_calls = 0

    def put_encrypted_payload(self, owner_account_id, source_session_id, plaintext):
        self.put_calls += 1
        digest = hashlib.sha256(plaintext).hexdigest()
        ref = f"opaque://{owner_account_id}/{source_session_id}/{digest}"
        self.payloads[ref] = plaintext
        return ref

    def get_decrypted_payload(self, content_ref):
        return self.payloads[content_ref]


class SharedSessionServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.registry = SharedQuarkRegistry(Path(self.temp.name) / "registry.sqlite3")
        self.registry.connect_shared_quark("one-shared-quark")
        self.registry.register_workbuddy_account("account-a", "cloud-a")
        self.registry.register_workbuddy_account("account-b", "cloud-b")
        self.store = FakeEncryptedPayloadStore()
        self.service = SharedSessionService(self.registry, self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_account_a_can_read_account_b_payload(self):
        metadata = self.service.publish(
            "account-b", "session-1", "Architecture plan", b'{"messages":[1,2]}'
        )
        read_back = self.service.read("account-a", metadata.record_id)
        self.assertEqual(read_back.payload, b'{"messages":[1,2]}')
        self.assertEqual(read_back.metadata.owner_account_id, "account-b")

    def test_historical_revision_remains_readable_after_session_update(self):
        original = self.service.publish(
            "account-b", "session-versioned", "Original title", b"version one"
        )
        updated = self.service.publish(
            "account-b", "session-versioned", "Updated title", b"version two"
        )
        self.assertEqual(original.record_id, updated.record_id)
        revisions = self.registry.list_accessible_session_revisions(
            "account-a", original.record_id
        )
        self.assertEqual(len(revisions), 1)
        self.assertEqual(revisions[0].owner_account_id, "account-b")
        previous = self.service.read_revision("account-a", revisions[0].revision_id)
        self.assertEqual(previous.payload, b"version one")
        self.assertEqual(previous.metadata.title, "Original title")
        current = self.service.read("account-a", updated.record_id)
        self.assertEqual(current.payload, b"version two")

    def test_republishing_identical_session_does_not_create_revision(self):
        first = self.service.publish(
            "account-b", "session-stable", "Same title", b"same payload"
        )
        second = self.service.publish(
            "account-b", "session-stable", "Same title", b"same payload"
        )
        self.assertEqual(first.record_id, second.record_id)
        self.assertEqual(
            self.registry.list_accessible_session_revisions("account-a", first.record_id),
            [],
        )

    def test_search_finds_other_account_sessions(self):
        self.service.publish("account-b", "session-2", "Shared project notes", b"payload")
        results = self.service.search("account-a", query="project")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].owner_account_id, "account-b")

    def test_search_supports_owner_filter_and_pagination(self):
        self.service.publish("account-a", "session-a", "Alpha", b"a")
        self.service.publish("account-b", "session-b", "Beta", b"b")
        results = self.service.search(
            "account-a", owner_account_id="account-b", limit=1, offset=0
        )
        self.assertEqual([item.owner_account_id for item in results], ["account-b"])

    def test_search_treats_sql_wildcards_as_literal_text(self):
        self.service.publish("account-a", "session-percent", "100% complete", b"one")
        self.service.publish("account-b", "session-other", "100 percent complete", b"two")
        results = self.service.search("account-b", query="%")
        self.assertEqual([item.title for item in results], ["100% complete"])

    def test_search_rejects_invalid_pagination(self):
        with self.assertRaises(ValueError):
            self.service.search("account-a", limit=0)
        with self.assertRaises(ValueError):
            self.service.search("account-a", offset=-1)

    def test_unknown_account_cannot_read_shared_payload(self):
        metadata = self.service.publish("account-b", "session-3", "Private ref", b"x")
        with self.assertRaises(KeyError):
            self.service.read("unknown-account", metadata.record_id)

    def test_invalid_title_is_rejected_before_payload_upload(self):
        calls_before = self.store.put_calls
        with self.assertRaises(ValueError):
            self.service.publish("account-b", "session-invalid", "x" * 1025, b"payload")
        self.assertEqual(self.store.put_calls, calls_before)

    def test_empty_payload_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.publish("account-b", "session-4", "Empty", b"")


if __name__ == "__main__":
    unittest.main()
