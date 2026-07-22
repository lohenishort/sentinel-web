"""Sentinel Web Storage package.

Defines the abstract :class:`StorageBackend` protocol and :class:`StorageError`
exception used by all storage implementations.
"""

from .protocol import StorageBackend
from .errors import StorageError

__all__ = [
    "StorageBackend",
    "StorageError",
]
