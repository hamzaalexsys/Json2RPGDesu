"""
Ontology store for managing entities and relationships.

Provides CRUD operations for the world bible (ontology).
"""

import uuid
import hashlib
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from .models import (
    Ontology, Entity, Relationship, EntityType, get_session
)

logger = logging.getLogger(__name__)


class OntologyStore:
    """
    Manages the ontology (world bible) in the database.
    
    Example:
        store = OntologyStore()
        
        # Create ontology
        ontology = store.create_ontology(source_text="Book content...")
        
        # Add entities
        store.add_entity(
            ontology_id=ontology.id,
            entity_id="gandalf_grey",
            entity_type=EntityType.CHARACTER,
            name="Gandalf the Grey",
            properties={"role": "mentor", "race": "wizard"}
        )
    """
    
    def __init__(self, session: Optional[Session] = None):
        """
        Initialize the ontology store.
        
        Args:
            session: Optional SQLAlchemy session.
        """
        self._session = session
        self._owns_session = session is None
    
    @property
    def session(self) -> Session:
        """Get the database session."""
        if self._session is None:
            self._session = get_session()
        return self._session
    
    def close(self) -> None:
        """Close the session if we own it."""
        if self._owns_session and self._session:
            self._session.close()
            self._session = None
    
    def __enter__(self) -> "OntologyStore":
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if exc_type is None:
            self.session.commit()
        else:
            self.session.rollback()
        self.close()
    
    # =========================================================================
    # ONTOLOGY OPERATIONS
    # =========================================================================
    
    def create_ontology(
        self,
        source_text: str,
        ontology_id: Optional[str] = None
    ) -> Ontology:
        """
        Create a new ontology.
        
        Args:
            source_text: Source text to hash for deduplication
            ontology_id: Optional custom ID
            
        Returns:
            Created Ontology object
        """
        source_hash = hashlib.sha256(source_text.encode()).hexdigest()[:64]
        
        # Check for existing ontology with same source
        existing = self.session.query(Ontology).filter(
            Ontology.source_hash == source_hash
        ).first()
        if existing:
            logger.info(f"Found existing ontology for source: {existing.id}")
            return existing
        
        ontology = Ontology(
            id=ontology_id or str(uuid.uuid4())[:16],
            source_hash=source_hash,
            entities_summary={},
            relationships_summary={}
        )
        self.session.add(ontology)
        self.session.flush()
        logger.info(f"Created new ontology: {ontology.id}")
        return ontology
    
    def get_ontology(self, ontology_id: str) -> Optional[Ontology]:
        """Get an ontology by ID."""
        return self.session.query(Ontology).filter(Ontology.id == ontology_id).first()
    
    def get_latest_ontology(self) -> Optional[Ontology]:
        """Get the most recently created ontology."""
        return self.session.query(Ontology).order_by(Ontology.created_at.desc()).first()
    
    def update_ontology_summary(
        self,
        ontology_id: str,
        entities_summary: Optional[Dict[str, Any]] = None,
        relationships_summary: Optional[Dict[str, Any]] = None
    ) -> Optional[Ontology]:
        """Update ontology summaries."""
        ontology = self.get_ontology(ontology_id)
        if ontology:
            if entities_summary is not None:
                ontology.entities_summary = entities_summary
            if relationships_summary is not None:
                ontology.relationships_summary = relationships_summary
            self.session.flush()
        return ontology
    
    # =========================================================================
    # ENTITY OPERATIONS
    # =========================================================================
    
    def add_entity(
        self,
        ontology_id: str,
        entity_id: str,
        entity_type: EntityType,
        name: str,
        properties: Optional[Dict[str, Any]] = None,
        source_chunks: Optional[List[str]] = None
    ) -> Entity:
        """
        Add an entity to the ontology (upsert: update if exists).
        
        Args:
            ontology_id: Parent ontology ID
            entity_id: Unique entity ID (snake_case)
            entity_type: Type of entity
            name: Display name
            properties: Additional properties
            source_chunks: List of chunk IDs that mention this entity
            
        Returns:
            Created or updated Entity object
        """
        # Check if entity already exists
        existing = self.session.query(Entity).filter(Entity.id == entity_id).first()
        
        if existing:
            # Update existing entity
            logger.debug(f"Updating existing entity: {entity_id}")
            existing.type = entity_type
            existing.name = name
            if properties:
                # Merge properties
                existing_props = existing.properties or {}
                existing_props.update(properties)
                existing.properties = existing_props
            if source_chunks:
                # Append new source chunks
                existing_chunks = existing.source_chunks or []
                for chunk in source_chunks:
                    if chunk not in existing_chunks:
                        existing_chunks.append(chunk)
                existing.source_chunks = existing_chunks
            existing.ontology_id = ontology_id
            self.session.flush()
            logger.debug(f"Updated entity: {entity_id} ({entity_type.value})")
            return existing
        
        # Create new entity
        entity = Entity(
            id=entity_id,
            type=entity_type,
            name=name,
            properties=properties or {},
            source_chunks=source_chunks or [],
            ontology_id=ontology_id
        )
        self.session.add(entity)
        self.session.flush()
        logger.debug(f"Added new entity: {entity_id} ({entity_type.value})")
        return entity
    
    def get_entity(self, entity_id: str) -> Optional[Entity]:
        """Get an entity by ID."""
        return self.session.query(Entity).filter(Entity.id == entity_id).first()
    
    def get_entities_by_type(
        self,
        ontology_id: str,
        entity_type: EntityType
    ) -> List[Entity]:
        """Get all entities of a specific type."""
        return self.session.query(Entity).filter(
            Entity.ontology_id == ontology_id,
            Entity.type == entity_type
        ).all()
    
    def get_all_entities(self, ontology_id: str) -> List[Entity]:
        """Get all entities in an ontology."""
        return self.session.query(Entity).filter(
            Entity.ontology_id == ontology_id
        ).all()
    
    def update_entity(self, entity_id: str, **kwargs) -> Optional[Entity]:
        """Update an entity's attributes."""
        entity = self.get_entity(entity_id)
        if entity:
            for key, value in kwargs.items():
                if hasattr(entity, key):
                    setattr(entity, key, value)
            self.session.flush()
        return entity
    
    def delete_entity(self, entity_id: str) -> bool:
        """Delete an entity."""
        entity = self.get_entity(entity_id)
        if entity:
            self.session.delete(entity)
            self.session.flush()
            return True
        return False
    
    def get_entity_ids(self, ontology_id: str) -> Dict[str, List[str]]:
        """
        Get all entity IDs grouped by type.
        
        Returns:
            Dictionary mapping type to list of IDs
        """
        result = {}
        for entity_type in EntityType:
            entities = self.get_entities_by_type(ontology_id, entity_type)
            result[entity_type.value] = [e.id for e in entities]
        return result
    
    # =========================================================================
    # RELATIONSHIP OPERATIONS
    # =========================================================================
    
    def add_relationship(
        self,
        ontology_id: str,
        source_entity_id: str,
        target_entity_id: str,
        relation_type: str,
        bidirectional: bool = False,
        strength: str = "moderate",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Relationship:
        """
        Add a relationship between entities (upsert: update if exists).
        
        Args:
            ontology_id: Parent ontology ID
            source_entity_id: Source entity ID
            target_entity_id: Target entity ID
            relation_type: Type of relationship
            bidirectional: Whether relationship goes both ways
            strength: Relationship strength
            metadata: Additional metadata
            
        Returns:
            Created or updated Relationship object
        """
        rel_id = f"{source_entity_id}_{relation_type}_{target_entity_id}"
        
        # Check if relationship already exists
        existing = self.session.query(Relationship).filter(Relationship.id == rel_id).first()
        
        if existing:
            # Update existing relationship
            logger.debug(f"Updating existing relationship: {rel_id}")
            existing.bidirectional = bidirectional
            existing.strength = strength
            if metadata:
                existing_meta = existing.extra_metadata or {}
                existing_meta.update(metadata)
                existing.extra_metadata = existing_meta
            existing.ontology_id = ontology_id
            self.session.flush()
            return existing
        
        # Create new relationship
        relationship = Relationship(
            id=rel_id,
            source_entity_id=source_entity_id,
            target_entity_id=target_entity_id,
            relation_type=relation_type,
            bidirectional=bidirectional,
            strength=strength,
            extra_metadata=metadata or {},
            ontology_id=ontology_id
        )
        self.session.add(relationship)
        self.session.flush()
        logger.debug(f"Added new relationship: {rel_id}")
        return relationship
    
    def get_relationship(self, relationship_id: str) -> Optional[Relationship]:
        """Get a relationship by ID."""
        return self.session.query(Relationship).filter(
            Relationship.id == relationship_id
        ).first()
    
    def get_relationships_for_entity(
        self,
        entity_id: str,
        include_incoming: bool = True
    ) -> List[Relationship]:
        """Get all relationships involving an entity."""
        query = self.session.query(Relationship).filter(
            Relationship.source_entity_id == entity_id
        )
        
        if include_incoming:
            incoming = self.session.query(Relationship).filter(
                Relationship.target_entity_id == entity_id
            )
            return query.all() + incoming.all()
        
        return query.all()
    
    def get_all_relationships(self, ontology_id: str) -> List[Relationship]:
        """Get all relationships in an ontology."""
        return self.session.query(Relationship).filter(
            Relationship.ontology_id == ontology_id
        ).all()
    
    def get_entities_related_to(
        self,
        entity_id: str,
        relation_type: Optional[str] = None
    ) -> List[Entity]:
        """Get entities related to a given entity."""
        query = self.session.query(Entity).join(
            Relationship,
            Relationship.target_entity_id == Entity.id
        ).filter(Relationship.source_entity_id == entity_id)
        
        if relation_type:
            query = query.filter(Relationship.relation_type == relation_type)
        
        return query.all()
    
    # =========================================================================
    # BULK OPERATIONS
    # =========================================================================
    
    def import_entities_from_dict(
        self,
        ontology_id: str,
        entities_data: List[Dict[str, Any]]
    ) -> int:
        """
        Import multiple entities from LLM output format.
        
        Args:
            ontology_id: Parent ontology ID
            entities_data: List of entity dictionaries
            
        Returns:
            Number of entities imported
        """
        count = 0
        for entity_data in entities_data:
            try:
                entity_type = EntityType(entity_data.get("type", "concept"))
            except ValueError:
                entity_type = EntityType.CONCEPT
            
            self.add_entity(
                ontology_id=ontology_id,
                entity_id=entity_data.get("id", str(uuid.uuid4())[:16]),
                entity_type=entity_type,
                name=entity_data.get("name", "Unknown"),
                properties=entity_data.get("properties", {}),
                source_chunks=entity_data.get("source_chunks", [])
            )
            count += 1
        
        self.session.commit()
        logger.info(f"Imported {count} entities")
        return count
    
    def import_relationships_from_dict(
        self,
        ontology_id: str,
        relationships_data: List[Dict[str, Any]]
    ) -> int:
        """
        Import multiple relationships from LLM output format.
        
        Args:
            ontology_id: Parent ontology ID
            relationships_data: List of relationship dictionaries
            
        Returns:
            Number of relationships imported
        """
        count = 0
        for rel_data in relationships_data:
            # Verify entities exist
            source_id = rel_data.get("source")
            target_id = rel_data.get("target")
            
            if not self.get_entity(source_id) or not self.get_entity(target_id):
                logger.warning(f"Skipping relationship with missing entity: {source_id} -> {target_id}")
                continue
            
            self.add_relationship(
                ontology_id=ontology_id,
                source_entity_id=source_id,
                target_entity_id=target_id,
                relation_type=rel_data.get("type", "related_to"),
                bidirectional=rel_data.get("bidirectional", False),
                strength=rel_data.get("strength", "moderate"),
                metadata=rel_data.get("metadata", {})
            )
            count += 1
        
        self.session.commit()
        logger.info(f"Imported {count} relationships")
        return count
    
    def export_ontology(self, ontology_id: str) -> Dict[str, Any]:
        """
        Export full ontology to dictionary format.
        
        Args:
            ontology_id: Ontology to export
            
        Returns:
            Dictionary with entities and relationships
        """
        entities = self.get_all_entities(ontology_id)
        relationships = self.get_all_relationships(ontology_id)
        
        return {
            "entities": {
                entity_type.value: [
                    {
                        "id": e.id,
                        "name": e.name,
                        "properties": e.properties
                    }
                    for e in entities if e.type == entity_type
                ]
                for entity_type in EntityType
            },
            "relationships": [
                {
                    "id": r.id,
                    "source": r.source_entity_id,
                    "target": r.target_entity_id,
                    "type": r.relation_type,
                    "bidirectional": r.bidirectional,
                    "strength": r.strength,
                    "metadata": r.extra_metadata
                }
                for r in relationships
            ]
        }

