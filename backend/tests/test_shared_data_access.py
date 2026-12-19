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

    def test_unknown_requester_cannot_use_shared_read_api(self):
        with self.assertRaises(KeyError):
            self.registry.list_accessible_bindings("not-registered")

    def test_unknown_owner_is_not_returned(self):
        with self.assertRaises(KeyError):
            self.registry.get_accessible_binding("account-a", "not-registered")


if __name__ == "__main__":
    unittest.main()
