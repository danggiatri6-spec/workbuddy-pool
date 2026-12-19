import tempfile
import unittest
from pathlib import Path

from buddypool.quark_registry import SharedQuarkRegistry


class SharedDataAccessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.registry = SharedQuarkRegistry(Path(self.temp.name) / "registry.sqlite3")
        self.registry.connect_shared_quark("one-shared-quark")
        self.registry.register_workbuddy_account("account-a", "cloud-a")
        self.registry.register_workbuddy_account("account-b", "cloud-b")

    def tearDown(self):
        self.temp.cleanup()

    def test_any_registered_account_can_discover_all_account_bindings(self):
        visible = self.registry.list_accessible_bindings("account-a")
        self.assertEqual(
            {item.workbuddy_account_id for item in visible},
            {"account-a", "account-b"},
        )

    def test_account_can_read_another_accounts_binding(self):
        binding = self.registry.get_accessible_binding("account-a", "account-b")
        self.assertEqual(binding.workbuddy_account_id, "account-b")
        self.assertEqual(binding.cloud_profile_id, "cloud-b")

    def test_session_owned_by_account_b_is_visible_to_account_a(self):
        saved = self.registry.upsert_shared_session(
            "account-b", "session-42", "Project discussion", "blob://encrypted/abc"
        )
        visible = self.registry.list_accessible_sessions("account-a")
        self.assertEqual(len(visible), 1)
        self.assertEqual(visible[0].record_id, saved.record_id)
        self.assertEqual(visible[0].owner_account_id, "account-b")

    def test_session_content_reference_can_be_read_cross_account(self):
        saved = self.registry.upsert_shared_session(
            "account-b", "session-43", "Research", "blob://encrypted/xyz"
        )
        read_back = self.registry.get_accessible_session("account-a", saved.record_id)
        self.assertEqual(read_back.content_ref, "blob://encrypted/xyz")
        self.assertEqual(read_back.owner_account_id, "account-b")

    def test_session_owner_filter_is_not_a_read_acl(self):
        self.registry.upsert_shared_session(
            "account-b", "session-44", "Another account", "blob://encrypted/owner-b"
        )
        visible = self.registry.list_accessible_sessions(
            "account-a", owner_account_id="account-b"
        )
        self.assertEqual([item.owner_account_id for item in visible], ["account-b"])

    def test_session_reindex_is_idempotent_by_owner_and_source_id(self):
        first = self.registry.upsert_shared_session(
            "account-b", "session-45", "Old title", "blob://encrypted/old"
        )
        second = self.registry.upsert_shared_session(
            "account-b", "session-45", "New title", "blob://encrypted/new"
        )
        self.assertEqual(first.record_id, second.record_id)
        self.assertEqual(len(self.registry.list_accessible_sessions("account-a")), 1)
        self.assertEqual(second.title, "New title")

    def test_unknown_requester_cannot_use_shared_read_api(self):
        with self.assertRaises(KeyError):
            self.registry.list_accessible_bindings("not-registered")

    def test_unknown_owner_is_not_returned(self):
        with self.assertRaises(KeyError):
            self.registry.get_accessible_binding("account-a", "not-registered")


if __name__ == "__main__":
    unittest.main()
