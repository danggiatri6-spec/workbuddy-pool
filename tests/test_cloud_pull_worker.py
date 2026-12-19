import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from buddypool.cloud_pull_worker import CloudPullWorker
from buddypool.quark_registry import SharedQuarkRegistry


class FakeProvider:
    def __init__(self, namespace, corrupt=False):
        self.namespace = namespace
        self.corrupt = corrupt
        self.requested_prefixes = []

    def download_snapshot(self, remote_prefix, destination):
        self.requested_prefixes.append(remote_prefix)
        destination.mkdir(parents=True)
        payload = b"session-data"
        digest = hashlib.sha256(payload).hexdigest()
        chunk = destination / "chunks" / digest[:2] / digest
        chunk.parent.mkdir(parents=True)
        chunk.write_bytes(b"tampered" if self.corrupt else payload)
        (destination / "manifest.json").write_text(json.dumps({
            "format_version": 1,
            "snapshot_id": "snap-1",
            "account_namespace": self.namespace,
            "files": [{"path": "sessions/data.json", "sha256": digest,
                       "size": len(payload)}],
        }), encoding="utf-8")
        return destination


class FakeRestorer:
    def __init__(self):
        self.restored = []

    def restore_profile(self, cloud_profile_id, staged_snapshot):
        self.restored.append((cloud_profile_id, (staged_snapshot / "sessions" / "data.json").read_bytes()))


class CloudPullWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.registry = SharedQuarkRegistry(Path(self.tmp.name) / "registry.db")
        self.registry.connect_shared_quark("shared-quark")
        self.binding = self.registry.register_workbuddy_account("wb-a", "cloud-profile-a")
        self.namespace = self.binding.remote_prefix.rstrip("/").split("/")[-1]

    def tearDown(self):
        self.tmp.cleanup()

    def test_worker_downloads_verifies_and_restores_matching_cloud_profile(self):
        provider = FakeProvider(self.namespace)
        restorer = FakeRestorer()
        worker = CloudPullWorker(self.registry, provider, restorer)
        self.assertTrue(worker.run_once())
        self.assertEqual(provider.requested_prefixes, [self.binding.remote_prefix])
        self.assertEqual(restorer.restored, [("cloud-profile-a", b"session-data")])
        self.assertEqual(self.registry.list_jobs()[0].status, "available")

    def test_invalid_snapshot_never_reaches_cloud_restorer(self):
        provider = FakeProvider(self.namespace, corrupt=True)
        restorer = FakeRestorer()
        worker = CloudPullWorker(self.registry, provider, restorer)
        self.assertTrue(worker.run_once())
        self.assertEqual(restorer.restored, [])
        self.assertEqual(self.registry.list_jobs()[0].status, "failed")

    def test_empty_queue_returns_false(self):
        self.registry.transition_job(self.registry.list_jobs()[0].job_id, "failed", "test")
        self.assertFalse(CloudPullWorker(
            self.registry, FakeProvider(self.namespace), FakeRestorer()
        ).run_once())

    def test_missing_cloud_profile_fails_closed(self):
        self.registry.transition_job(self.registry.list_jobs()[0].job_id, "failed", "fixture")
        self.registry.register_workbuddy_account("wb-no-profile")
        provider = FakeProvider(self.namespace)
        restorer = FakeRestorer()
        worker = CloudPullWorker(self.registry, provider, restorer)
        self.assertTrue(worker.run_once())
        failed = [job for job in self.registry.list_jobs() if job.workbuddy_account_id == "wb-no-profile"]
        self.assertEqual(failed[0].status, "failed")
        self.assertEqual(restorer.restored, [])

    def test_cloud_restore_error_is_recorded_without_marking_available(self):
        class FailingRestorer:
            def restore_profile(self, cloud_profile_id, staged_snapshot):
                raise RuntimeError("simulated restore failure")

        worker = CloudPullWorker(self.registry, FakeProvider(self.namespace), FailingRestorer())
        self.assertTrue(worker.run_once())
        self.assertEqual(self.registry.list_jobs()[0].status, "failed")

    def test_job_is_atomically_claimed_and_not_claimed_twice(self):
        first = self.registry.claim_next_job()
        second = self.registry.claim_next_job()
        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(first.status, "downloading")


if __name__ == "__main__":
    unittest.main()
