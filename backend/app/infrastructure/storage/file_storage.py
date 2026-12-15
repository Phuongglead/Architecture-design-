"""File-storage subsystem: ``IFileStorage`` and its implementations.

The API server and a separate worker share uploaded files through this
interface. ``LocalFileStorage`` (default) writes under ``settings.upload_dir``;
``S3FileStorage`` (optional, needs boto3) uses an S3-compatible object store.
A key is an opaque, path-like string stored on the owning row.
"""
from __future__ import annotations

import os
import re
import uuid
from abc import ABC, abstractmethod

from app.core.config import Settings


class IFileStorage(ABC):
    """Round-trips bytes by key. Deleting a missing key must not raise (idempotent jobs)."""

    @abstractmethod
    def write(self, key: str, data: bytes) -> str: ...

    @abstractmethod
    def read(self, key: str) -> bytes: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @staticmethod
    def new_key(folder: str, filename: str) -> str:
        """Collision-resistant key such as ``chapter_3/1a2b3c4d_notes.pdf``."""
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "upload"
        return f"{folder}/{uuid.uuid4().hex[:8]}_{safe}"


class LocalFileStorage(IFileStorage):
    def __init__(self, root: str) -> None:
        self.root = root

    def _abs(self, key: str) -> str:
        path = os.path.normpath(os.path.join(self.root, key))
        if not path.startswith(os.path.normpath(self.root)):
            raise ValueError("storage key escapes root")
        return path

    def write(self, key: str, data: bytes) -> str:
        path = self._abs(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return key

    def read(self, key: str) -> bytes:
        with open(self._abs(key), "rb") as f:
            return f.read()

    def delete(self, key: str) -> None:
        try:
            os.remove(self._abs(key))
        except OSError:
            pass

    def exists(self, key: str) -> bool:
        return os.path.exists(self._abs(key))


class S3FileStorage(IFileStorage):
    def __init__(self, settings: Settings) -> None:
        import boto3  # optional dependency, only needed when storage_backend=s3

        self._bucket = settings.s3_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        )

    def write(self, key: str, data: bytes) -> str:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
        return key

    def read(self, key: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=key)["Body"].read()

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except Exception:  # noqa: BLE001 - delete is best-effort/idempotent
            pass

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except Exception:  # noqa: BLE001
            return False


def create_file_storage(settings: Settings) -> IFileStorage:
    if settings.storage_backend == "s3":
        return S3FileStorage(settings)
    return LocalFileStorage(settings.upload_dir)
