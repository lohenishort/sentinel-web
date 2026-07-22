"""Sentinel Web Storage package.

Defines the abstract :class:`StorageBackend` protocol and :class:`StorageError`
exception used by all storage implementations.
"""

from .protocol import BlobStore, LeaseStore, StorageBackend, StorageTransaction, TaskQueue
from .errors import StorageError

__all__ = [
    "StorageBackend",
    "StorageTransaction",
    "TaskQueue",
    "LeaseStore",
    "BlobStore",
    "StorageError",
]
