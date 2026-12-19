import tempfile
import unittest
from pathlib import Path

from buddypool.quark_registry import QuarkAccountMismatch, SharedQuarkRegistry


class SharedQuarkRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = SharedQuarkRegistry(Path(self.tmp.name) / "registry.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_accounts_wait_for_one_shared_quark_authorization(self):
        a = self.registry.register_workbuddy_account("wb-a", "cloud-a")
        b = self.registry.register_workbuddy_account("wb-b", "cloud-b")
        self.assertEqual(a.state, "awaiting_quark_auth")
        self.assertEqual(b.state, "awaiting_quark_auth")
        self.assertEqual(self.registry.list_jobs(), [])

        self.registry.connect_shared_quark("quark-account-1", "shared drive")
        bindings = self.registry.list_bindings()
        self.assertEqual({x.quark_account_key for x in bindings}, {"quark-account-1"})
        jobs = self.registry.list_jobs("queued")
        self.assertEqual({x.workbuddy_account_id for x in jobs}, {"wb-a", "wb-b"})

    def test_new_account_automatically_queues_using_existing_shared_auth(self):
        self.registry.connect_shared_quark("quark-account-1")
        binding = self.registry.register_workbuddy_account("wb-a")
        jobs = self.registry.list_jobs("queued")
        self.assertEqual(binding.state, "queued")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0].remote_prefix, binding.remote_prefix)

    def test_account_paths_are_stable_and_isolated(self):
        a = self.registry.register_workbuddy_account("wb-a")
        b = self.registry.register_workbuddy_account("wb-b")
        self.assertNotEqual(a.remote_prefix, b.remote_prefix)
        self.assertNotIn("wb-a", a.remote_prefix)

    def test_different_quark_identity_is_rejected(self):
        self.registry.connect_shared_quark("quark-account-1")
        with self.assertRaises(QuarkAccountMismatch):
            self.registry.connect_shared_quark("quark-account-2")

    def test_duplicate_registration_does_not_duplicate_active_job(self):
        self.registry.connect_shared_quark("quark-account-1")
        self.registry.register_workbuddy_account("wb-a")
        self.registry.register_workbuddy_account("wb-a")
        self.assertEqual(len(self.registry.list_jobs("queued")), 1)

    def test_reconnecting_same_shared_quark_does_not_requeue_completed_accounts(self):
        self.registry.connect_shared_quark("quark-account-1")
        self.registry.register_workbuddy_account("wb-a")
        job = self.registry.list_jobs("queued")[0]
        for status in ("downloading", "verifying", "applying", "available"):
            self.registry.transition_job(job.job_id, status)
        self.registry.connect_shared_quark("quark-account-1")
        self.assertEqual(self.registry.list_jobs("queued"), [])

    def test_reregistering_available_account_does_not_start_another_pull(self):
        self.registry.connect_shared_quark("quark-account-1")
        self.registry.register_workbuddy_account("wb-a")
        job = self.registry.list_jobs("queued")[0]
        for status in ("downloading", "verifying", "applying", "available"):
            self.registry.transition_job(job.job_id, status)
        self.registry.register_workbuddy_account("wb-a")
        self.assertEqual(len(self.registry.list_jobs()), 1)
        self.assertEqual(self.registry.list_bindings()[0].state, "available")

    def test_failed_job_can_be_retried_explicitly(self):
        self.registry.connect_shared_quark("quark-account-1")
        self.registry.register_workbuddy_account("wb-a")
        job = self.registry.list_jobs("queued")[0]
        self.registry.transition_job(job.job_id, "failed", "network_error")
        retry = self.registry.retry_failed("wb-a")
        self.assertIsNotNone(retry)
        self.assertEqual(retry.status, "queued")
        self.assertEqual(self.registry.list_bindings()[0].state, "queued")

    def test_job_state_machine_rejects_skipping_verification(self):
        self.registry.connect_shared_quark("quark-account-1")
        self.registry.register_workbuddy_account("wb-a")
        job = self.registry.list_jobs("queued")[0]
        with self.assertRaises(ValueError):
            self.registry.transition_job(job.job_id, "available")
        self.registry.transition_job(job.job_id, "downloading")
        self.registry.transition_job(job.job_id, "verifying")
        self.registry.transition_job(job.job_id, "applying")
        self.registry.transition_job(job.job_id, "available")
        self.assertEqual(self.registry.list_bindings()[0].state, "available")


