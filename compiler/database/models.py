"""
SQLAlchemy models for the Narrative-to-Engine Compiler database.

Implements the full 13-table schema for storing:
- Ontology (entities, relationships)
- Scenes and choices
- Combat encounters
- Items and effects
- Validation state
- Generation logs
"""

import json
import logging
import os
from datetime import datetime
from typing import Optional, Dict, Any, List
from sqlalchemy import (
    create_engine, Column, String, Integer, Boolean, 
    DateTime, Text, ForeignKey, JSON, Float, Enum as SQLEnum
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session
from sqlalchemy.engine import Engine
import enum

from compiler.config import get_config

Base = declarative_base()

# ============================================================================
# ENUMS
# ============================================================================

class EntityType(enum.Enum):
    CHARACTER = "character"
    LOCATION = "location"
    ITEM = "item"
    CONCEPT = "concept"
    ENEMY = "enemy"


class SceneType(enum.Enum):
    NARRATIVE = "narrative"
    COMBAT = "combat"
    DIALOGUE = "dialogue"
    PUZZLE = "puzzle"
    ENDING = "ending"


class ChoiceType(enum.Enum):
    SIMPLE = "simple"
    COMBAT = "combat"
    VOTING = "voting"
    REQUIRES_VOTE = "requires_vote"


class RefType(enum.Enum):
    NEXT = "next"
    SUCCESS = "success"
    FAILURE = "failure"
    VOTING_OPTION = "voting_option"


class IssueSeverity(enum.Enum):
    ERROR = "error"
    WARNING = "warning"


class IssueType(enum.Enum):
    DANGLING_REF = "dangling_ref"
    UNREACHABLE = "unreachable"
    DEAD_END = "dead_end"
    MISSING_CHOICE = "missing_choice"
    INVALID_COMBAT = "invalid_combat"
    INVALID_VOTING = "invalid_voting"


# ============================================================================
# ONTOLOGY TABLES
# ============================================================================

class Ontology(Base):
    """Stores the world bible - summary of extracted entities and relationships."""
    __tablename__ = "ontology"
    
    id = Column(String(64), primary_key=True)
    source_hash = Column(String(64), nullable=False)
    entities_summary = Column(JSON, default=dict)
    relationships_summary = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    entities = relationship("Entity", back_populates="ontology", cascade="all, delete-orphan")
    relationships_list = relationship("Relationship", back_populates="ontology", cascade="all, delete-orphan")


class Entity(Base):
    """Stores extracted entities (characters, locations, items, etc.)."""
    __tablename__ = "entities"
    
    id = Column(String(128), primary_key=True)
    type = Column(SQLEnum(EntityType), nullable=False)
    name = Column(String(256), nullable=False)
    properties = Column(JSON, default=dict)
    source_chunks = Column(JSON, default=list)  # List of chunk IDs
    ontology_id = Column(String(64), ForeignKey("ontology.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    ontology = relationship("Ontology", back_populates="entities")
    combats = relationship("Combat", back_populates="enemy_entity")
    items = relationship("Item", back_populates="entity")


class Relationship(Base):
    """Stores relationships between entities."""
    __tablename__ = "relationships"
    
    id = Column(String(128), primary_key=True)
    source_entity_id = Column(String(128), ForeignKey("entities.id"), nullable=False)
    target_entity_id = Column(String(128), ForeignKey("entities.id"), nullable=False)
    relation_type = Column(String(64), nullable=False)
    bidirectional = Column(Boolean, default=False)
    strength = Column(String(32), default="moderate")  # strong, moderate, weak
    extra_metadata = Column(JSON, default=dict)
    ontology_id = Column(String(64), ForeignKey("ontology.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    ontology = relationship("Ontology", back_populates="relationships_list")
    source_entity = relationship("Entity", foreign_keys=[source_entity_id])
    target_entity = relationship("Entity", foreign_keys=[target_entity_id])


# ============================================================================
# SCENE AND CHOICE TABLES
# ============================================================================

class Scene(Base):
    """Stores generated scene fragments."""
    __tablename__ = "scenes"
    
    id = Column(String(128), primary_key=True)
    title = Column(String(256))
    description_text = Column(Text, nullable=False)
    description_color = Column(String(32), default="dialogue")
    scene_type = Column(SQLEnum(SceneType), default=SceneType.NARRATIVE)
    chapter = Column(String(64))
    sequence_order = Column(Integer, default=0)
    is_terminal = Column(Boolean, default=False)
    is_validated = Column(Boolean, default=False)
    raw_llm_output = Column(JSON)
    extra_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    choices = relationship("Choice", back_populates="scene", cascade="all, delete-orphan")
    outgoing_refs = relationship("SceneRef", foreign_keys="SceneRef.source_scene_id", 
                                  back_populates="source_scene", cascade="all, delete-orphan")
    incoming_refs = relationship("SceneRef", foreign_keys="SceneRef.target_scene_id",
                                  back_populates="target_scene")
    graph_data = relationship("SceneGraph", back_populates="scene", uselist=False,
                              cascade="all, delete-orphan")
    validation_logs = relationship("ValidationLog", back_populates="scene",
                                   cascade="all, delete-orphan")
    
    def to_game_format(self) -> Dict[str, Any]:
        """Convert to game engine JSON format."""
        return {
            "title": self.title,
            "description": {
                "text": self.description_text,
                "color": self.description_color
            },
            "choices": [choice.to_game_format() for choice in self.choices]
        }


class Choice(Base):
    """Stores choices for scenes."""
    __tablename__ = "choices"
    
    id = Column(String(128), primary_key=True)
    scene_id = Column(String(128), ForeignKey("scenes.id"), nullable=False)
    choice_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    choice_type = Column(SQLEnum(ChoiceType), default=ChoiceType.SIMPLE)
    next_scene_id = Column(String(128))  # For simple choices
    success_scene_id = Column(String(128))  # For combat
    failure_scene_id = Column(String(128))  # For combat
    effect_id = Column(String(128), ForeignKey("effects.id"))
    combat_id = Column(String(128), ForeignKey("combats.id"))
    voting_id = Column(String(128), ForeignKey("voting_systems.id"))
    requires_vote_data = Column(JSON)  # Inline for simplicity
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    scene = relationship("Scene", back_populates="choices")
    effect = relationship("Effect")
    combat = relationship("Combat")
    voting_system = relationship("VotingSystemModel")
    
    def to_game_format(self) -> Dict[str, Any]:
        """Convert to game engine JSON format."""
        result = {"text": self.text}
        
        if self.choice_type == ChoiceType.SIMPLE:
            result["next_scene"] = self.next_scene_id or "end"
        elif self.choice_type == ChoiceType.COMBAT:
            if self.combat:
                result["combat"] = self.combat.to_game_format()
            result["success"] = self.success_scene_id or "end"
            result["failure"] = self.failure_scene_id or "end"
        elif self.choice_type == ChoiceType.VOTING:
            if self.voting_system:
                result["voting_system"] = self.voting_system.to_game_format()
        elif self.choice_type == ChoiceType.REQUIRES_VOTE:
            if self.requires_vote_data:
                result["requires_vote"] = self.requires_vote_data
        
        if self.effect:
            result["effect"] = self.effect.to_game_format()
        
        return result


# ============================================================================
# COMBAT AND ITEMS
# ============================================================================

class Combat(Base):
    """Stores combat encounter definitions."""
    __tablename__ = "combats"
    
    id = Column(String(128), primary_key=True)
    enemy_entity_id = Column(String(128), ForeignKey("entities.id"))
    name = Column(String(256), nullable=False)
    health = Column(Integer, nullable=False, default=50)
    attack = Column(Integer, nullable=False, default=10)
    defense = Column(Integer, nullable=False, default=5)
    color = Column(String(32), default="red")
    behavior_patterns = Column(JSON, default=dict)
    loot_table = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    enemy_entity = relationship("Entity", back_populates="combats")
    
    def to_game_format(self) -> Dict[str, Any]:
        """Convert to game engine combat format."""
        return {
            "name": self.name,
            "health": self.health,
            "attack": self.attack,
            "defense": self.defense,
            "color": self.color
        }


class Item(Base):
    """Stores item definitions."""
    __tablename__ = "items"
    
    id = Column(String(128), primary_key=True)
    entity_id = Column(String(128), ForeignKey("entities.id"))
    name = Column(String(256), nullable=False)
    item_type = Column(String(32), default="misc")  # consumable, equipment, key, quest
    effect_id = Column(String(128), ForeignKey("effects.id"))
    description = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    entity = relationship("Entity", back_populates="items")
    effect = relationship("Effect")


class Effect(Base):
    """Stores effect definitions."""
    __tablename__ = "effects"
    
    id = Column(String(128), primary_key=True)
    heal = Column(Integer)
    buff_attack = Column(Integer)
    buff_defense = Column(Integer)
    damage = Column(Integer)
    poison_duration = Column(Integer)
    poison_damage = Column(Integer)
    burn_duration = Column(Integer)
    burn_damage = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def to_game_format(self) -> Dict[str, Any]:
        """Convert to game engine effect format."""
        result = {}
        if self.heal:
            result["heal"] = self.heal
        if self.buff_attack:
            result["buff_attack"] = self.buff_attack
        if self.buff_defense:
            result["buff_defense"] = self.buff_defense
        if self.damage:
            result["damage"] = self.damage
        if self.poison_duration and self.poison_damage:
            result["poison"] = {
                "duration": self.poison_duration,
                "damage": self.poison_damage
            }
        if self.burn_duration and self.burn_damage:
            result["burn"] = {
                "duration": self.burn_duration,
                "damage": self.burn_damage
            }
        return result


class VotingSystemModel(Base):
    """Stores voting system definitions."""
    __tablename__ = "voting_systems"
    
    id = Column(String(128), primary_key=True)
    vote_type = Column(String(32), default="majority")  # majority, unanimous
    tie_breaker = Column(String(32), default="random")  # random, first, revote
    options = Column(JSON, nullable=False)  # List of {text, scene, effect}
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def to_game_format(self) -> Dict[str, Any]:
        """Convert to game engine voting format."""
        return {
            "type": self.vote_type,
            "options": self.options,
            "tie_breaker": self.tie_breaker
        }


# ============================================================================
# VALIDATION AND GRAPH TABLES
# ============================================================================

class SceneRef(Base):
    """Tracks all scene references for validation."""
    __tablename__ = "scene_refs"
    
    id = Column(String(128), primary_key=True)
    source_scene_id = Column(String(128), ForeignKey("scenes.id"), nullable=False)
    target_scene_id = Column(String(128), ForeignKey("scenes.id", ondelete="SET NULL"))
    target_scene_name = Column(String(128), nullable=False)  # Original reference
    ref_type = Column(SQLEnum(RefType), nullable=False)
    is_resolved = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    source_scene = relationship("Scene", foreign_keys=[source_scene_id],
                                back_populates="outgoing_refs")
    target_scene = relationship("Scene", foreign_keys=[target_scene_id],
                                back_populates="incoming_refs")


class SceneGraph(Base):
    """Stores computed graph data for each scene."""
    __tablename__ = "scene_graph"
    
    scene_id = Column(String(128), ForeignKey("scenes.id"), primary_key=True)
    incoming_edges = Column(JSON, default=list)  # List of scene IDs
    outgoing_edges = Column(JSON, default=list)  # List of scene IDs
    reachable_from_start = Column(Boolean, default=False)
    reaches_end = Column(Boolean, default=False)
    min_depth_from_start = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    scene = relationship("Scene", back_populates="graph_data")


class ValidationLog(Base):
    """Logs validation issues and fixes."""
    __tablename__ = "validation_log"
    
    id = Column(String(128), primary_key=True)
    scene_id = Column(String(128), ForeignKey("scenes.id"))
    issue_type = Column(SQLEnum(IssueType), nullable=False)
    severity = Column(SQLEnum(IssueSeverity), nullable=False)
    message = Column(Text, nullable=False)
    details = Column(JSON, default=dict)
    auto_fixed = Column(Boolean, default=False)
    fix_details = Column(JSON)
    detected_at = Column(DateTime, default=datetime.utcnow)
    fixed_at = Column(DateTime)
    
    # Relationships
    scene = relationship("Scene", back_populates="validation_logs")


# ============================================================================
# TEXT PROCESSING TABLES
# ============================================================================

class TextChunk(Base):
    """Stores text chunks for RAG."""
    __tablename__ = "text_chunks"
    
    id = Column(String(128), primary_key=True)
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    source_file = Column(String(512))
    embedding_id = Column(String(128))  # Reference to vector store
    extracted_entities = Column(JSON, default=list)
    extra_metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)


class GenerationLog(Base):
    """Logs all LLM generation calls for debugging."""
    __tablename__ = "generation_log"
    
    id = Column(String(128), primary_key=True)
    agent_name = Column(String(64), nullable=False)
    input_hash = Column(String(64))
    prompt_system = Column(Text)
    prompt_user = Column(Text)
    response = Column(Text)
    success = Column(Boolean, default=True)
    error_message = Column(Text)
    retry_count = Column(Integer, default=0)
    duration_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


def get_engine() -> Engine:
    """Get or create the database engine."""
    global _engine
    if _engine is None:
        config = get_config()
        logger = logging.getLogger(__name__)
        
        # Check if we're in OneDrive - use temp directory to avoid sync issues
        cwd = os.getcwd()
        is_onedrive = "OneDrive" in cwd
        
        if is_onedrive:
            # Use temp file database to avoid OneDrive locking issues
            # (in-memory doesn't work because each session gets separate DB)
            import tempfile
            temp_dir = os.path.join(tempfile.gettempdir(), "json2rpg_compiler")
            os.makedirs(temp_dir, exist_ok=True)
            db_path = os.path.join(temp_dir, "compiler.db")
            db_url = f"sqlite:///{db_path}"
            logger.warning(f"OneDrive detected. Using temp database: {db_path}")
        else:
            db_path = str(config.database.sqlite_path)
            db_url = f"sqlite:///{db_path}"
        
        # Create engine with file-based DB settings
        _engine = create_engine(
            db_url,
            echo=config.debug,
            connect_args={
                "timeout": 60,
                "check_same_thread": False
            },
            pool_pre_ping=True,
            pool_recycle=3600
        )
        
        # Enable WAL mode for better concurrency
        from sqlalchemy import event
        
        @event.listens_for(_engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.execute("PRAGMA busy_timeout=60000")
            except Exception:
                pass  # Ignore pragma errors
            cursor.close()
    
    return _engine


def get_session() -> Session:
    """Get a new database session."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(bind=get_engine())
    return _SessionLocal()


def dispose_engine() -> None:
    """Dispose of the engine and reset globals."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
        _SessionLocal = None


def init_db() -> None:
    """Initialize the database, creating all tables."""
    # Reset any existing connections first
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
        _engine = None
        _SessionLocal = None
    
    engine = get_engine()
    Base.metadata.create_all(engine)

