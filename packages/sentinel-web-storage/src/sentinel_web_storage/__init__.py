"""Sentinel Web Storage package.

Defines the abstract :class:`StorageBackend` protocol and :class:`StorageError`
exception used by all storage implementations.
"""

from .errors import StorageError
from .protocol import BlobStore, LeaseStore, StorageBackend, StorageTransaction, TaskQueue

__all__ = [
    "BlobStore",
    "LeaseStore",
    "StorageBackend",
    "StorageError",
    "StorageTransaction",
    "TaskQueue",
]
