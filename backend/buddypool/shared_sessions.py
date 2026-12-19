"""Shared session orchestration over an encrypted payload-store adapter.

The registry stores metadata and opaque content references only. A production
adapter must encrypt before durable storage and decrypt only after an authorized
shared-pool lookup. This module deliberately does not invent a cipher or a Quark
transport implementation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .quark_registry import SharedQuarkRegistry, SharedSessionRecord, SharedSessionRevision


class EncryptedSessionPayloadStore(Protocol):
    """Boundary implemented by a real client-side encrypted blob store."""

    def put_encrypted_payload(
        self, owner_account_id: str, source_session_id: str, plaintext: bytes
    ) -> str:
        """Encrypt and durably store payload; return an opaque stable reference."""

    def get_decrypted_payload(self, content_ref: str) -> bytes:
        """Resolve, authenticate, decrypt and return payload bytes."""


@dataclass(frozen=True)
class SharedSession:
    metadata: SharedSessionRecord
    payload: bytes


class SharedSessionService:
    """Publish and read session payloads through the shared-data access policy."""

    def __init__(
        self, registry: SharedQuarkRegistry, payload_store: EncryptedSessionPayloadStore
    ) -> None:
        self.registry = registry
        self.payload_store = payload_store

    def publish(
        self,
        owner_account_id: str,
        source_session_id: str,
        title: str,
        plaintext: bytes,
    ) -> SharedSessionRecord:
        if not isinstance(plaintext, bytes) or not plaintext:
            raise ValueError("plaintext must be non-empty bytes")
        owner = owner_account_id.strip() if isinstance(owner_account_id, str) else ""
        source_id = source_session_id.strip() if isinstance(source_session_id, str) else ""
        if not owner or len(owner) > 256:
            raise ValueError("owner_account_id must be a non-empty string of at most 256 characters")
        if not source_id or len(source_id) > 256:
            raise ValueError("source_session_id must be a non-empty string of at most 256 characters")
        if not isinstance(title, str) or len(title) > 1024:
            raise ValueError("title must be a string of at most 1024 characters")
        # Validate ownership and all local metadata before creating a remote object.
        # This avoids orphaned blobs for malformed requests or unknown account IDs.
        self.registry.get_accessible_binding(owner, owner)
        content_ref = self.payload_store.put_encrypted_payload(owner, source_id, plaintext)
        if (
            not isinstance(content_ref, str)
            or not content_ref.strip()
            or len(content_ref) > 2048
        ):
            raise ValueError(
                "payload store must return a non-empty content reference of at most 2048 characters"
            )
        return self.registry.upsert_shared_session(
            owner, source_id, title, content_ref
        )

    def read(
        self, requesting_account_id: str, record_id: str
    ) -> SharedSession:
        metadata = self.registry.get_accessible_session(
            requesting_account_id, record_id
        )
        payload = self.payload_store.get_decrypted_payload(metadata.content_ref)
        if not isinstance(payload, bytes):
            raise TypeError("payload store must return bytes")
        return SharedSession(metadata=metadata, payload=payload)

    def read_revision(
        self, requesting_account_id: str, revision_id: int
    ) -> SharedSession:
        revision: SharedSessionRevision = self.registry.get_accessible_session_revision(
            requesting_account_id, revision_id
        )
        payload = self.payload_store.get_decrypted_payload(revision.content_ref)
        if not isinstance(payload, bytes):
            raise TypeError("payload store must return bytes")
        metadata = SharedSessionRecord(
            record_id=revision.record_id,
            owner_account_id=revision.owner_account_id,
            source_session_id=revision.source_session_id,
            title=revision.title,
            content_ref=revision.content_ref,
            updated_at=revision.updated_at,
        )
        return SharedSession(metadata=metadata, payload=payload)

    def search(
        self,
        requesting_account_id: str,
        query: str = "",
        owner_account_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[SharedSessionRecord]:
        return self.registry.list_accessible_sessions(
            requesting_account_id,
            owner_account_id=owner_account_id,
            search=query,
            limit=limit,
            offset=offset,
        )
