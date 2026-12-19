"""Execute queued pulls through injected official-provider and cloud adapters.

No Quark endpoint or WorkBuddy cloud-computer API is hard-coded here. The
provider and restorer must be supplied by adapters using officially supported
authorization/transfer interfaces.
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Callable, Protocol

from .quark_registry import PullJob, SharedQuarkRegistry
from .snapshot_package import stage_snapshot


class QuarkSnapshotProvider(Protocol):
    def download_snapshot(self, remote_prefix: str, destination: Path) -> Path:
        """Download one account's complete snapshot package and return its directory."""


class CloudProfileRestorer(Protocol):
    def restore_profile(self, cloud_profile_id: str, staged_snapshot: Path) -> None:
        """Safely apply staged files to the mapped cloud profile with rollback support."""


class CloudPullWorker:
    def __init__(
        self,
        registry: SharedQuarkRegistry,
        provider: QuarkSnapshotProvider,
        restorer: CloudProfileRestorer,
        on_error: Callable[[PullJob, str], None] | None = None,
    ):
        self.registry = registry
        self.provider = provider
        self.restorer = restorer
        self.on_error = on_error

    @staticmethod
    def _account_namespace(remote_prefix: str) -> str:
        namespace = remote_prefix.rstrip("/").rsplit("/", 1)[-1]
        if not namespace:
            raise ValueError("invalid_account_namespace")
        return namespace

    def run_once(self) -> bool:
        """Claim and execute one queued job. Return False when the queue is empty."""
        job = self.registry.claim_next_job()
        if job is None:
            return False
        current_state = "downloading"
        try:
            if not job.cloud_profile_id:
                raise ValueError("missing_cloud_profile_id")
            with tempfile.TemporaryDirectory(prefix="buddypool-pull-") as temp:
                root = Path(temp)
                downloaded = self.provider.download_snapshot(
                    job.remote_prefix, root / "download"
                )
                current_state = "verifying"
                self.registry.transition_job(job.job_id, "verifying")
                staged = root / "staged"
                stage_snapshot(
                    downloaded,
                    staged,
                    expected_account_namespace=self._account_namespace(job.remote_prefix),
                )
                current_state = "applying"
                self.registry.transition_job(job.job_id, "applying")
                self.restorer.restore_profile(job.cloud_profile_id, staged)
            self.registry.transition_job(job.job_id, "available")
            return True
        except Exception as exc:
            error_code = str(exc) if isinstance(exc, ValueError) and str(exc).isidentifier() else (
                "provider_error" if current_state == "downloading" else
                "snapshot_verification_error" if current_state == "verifying" else
                "cloud_restore_error"
            )
            self.registry.transition_job(job.job_id, "failed", error_code)
            if self.on_error:
                self.on_error(job, error_code)
            return True

    def drain(self, max_jobs: int = 100) -> int:
        """Process at most max_jobs jobs, returning the number claimed."""
        if max_jobs < 1:
            raise ValueError("max_jobs must be positive")
        completed = 0
        while completed < max_jobs and self.run_once():
            completed += 1
        return completed
