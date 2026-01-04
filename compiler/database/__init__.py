"""
Database module for the Narrative-to-Engine Compiler.

Provides SQLAlchemy models and ChromaDB integration for storing
entities, relationships, scenes, and fragments.
"""

from .models import (
    Base,
    Ontology,
    Entity,
    Relationship,
    Scene,
    Choice,
    Combat,
    Item,
    Effect,
    VotingSystemModel,
    SceneRef,
    SceneGraph,
    ValidationLog,
    TextChunk,
    GenerationLog,
    get_engine,
    get_session,
    init_db
)
from .fragment_store import FragmentStore
from .ontology_store import OntologyStore
from .vector_store import VectorStore

__all__ = [
    "Base",
    "Ontology",
    "Entity",
    "Relationship",
    "Scene",
    "Choice",
    "Combat",
    "Item",
    "Effect",
    "VotingSystemModel",
    "SceneRef",
    "SceneGraph",
    "ValidationLog",
    "TextChunk",
    "GenerationLog",
    "get_engine",
    "get_session",
    "init_db",
    "FragmentStore",
    "OntologyStore",
    "VectorStore"
]

