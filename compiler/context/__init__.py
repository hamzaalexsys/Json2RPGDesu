"""
Context distribution system for the compiler.

Ensures agents receive ALL relevant book content for their tasks,
not just a limited subset.
"""

from .chunk_index import ChunkIndex
from .distributor import ContextDistributor

__all__ = [
    "ChunkIndex",
    "ContextDistributor"
]


