"""
Vector store wrapper for ChromaDB.

Provides semantic search capabilities for text chunks.
"""

import uuid
import logging
from typing import Optional, List, Dict, Any
from pathlib import Path

logger = logging.getLogger(__name__)

# Try to import chromadb, provide fallback if not available
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    logger.warning("ChromaDB not available. Vector search will be disabled.")


class VectorStore:
    """
    Wrapper for ChromaDB vector database.
    
    Provides semantic search over text chunks for RAG.
    
    Example:
        store = VectorStore()
        
        # Add chunks
        store.add_chunks([
            {"id": "chunk_1", "content": "Gandalf is a wizard...", "metadata": {}},
            {"id": "chunk_2", "content": "Frodo carries the ring...", "metadata": {}}
        ])
        
        # Search
        results = store.search("Who is the wizard?", top_k=5)
    """
    
    def __init__(self, persist_path: Optional[Path] = None, collection_name: str = "story_chunks"):
        """
        Initialize the vector store.
        
        Args:
            persist_path: Path to persist the database
            collection_name: Name of the collection to use
        """
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._persist_path = persist_path
        
        if CHROMADB_AVAILABLE:
            self._init_chromadb()
    
    def _init_chromadb(self) -> None:
        """Initialize ChromaDB client and collection."""
        try:
            if self._persist_path:
                self._persist_path.mkdir(parents=True, exist_ok=True)
                self._client = chromadb.PersistentClient(
                    path=str(self._persist_path),
                    settings=Settings(anonymized_telemetry=False)
                )
            else:
                self._client = chromadb.Client(
                    settings=Settings(anonymized_telemetry=False)
                )
            
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"description": "Story text chunks for RAG"}
            )
            logger.info(f"Initialized ChromaDB collection: {self.collection_name}")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            self._client = None
            self._collection = None
    
    @property
    def is_available(self) -> bool:
        """Check if vector store is available."""
        return CHROMADB_AVAILABLE and self._collection is not None
    
    def add_chunks(
        self,
        chunks: List[Dict[str, Any]],
        batch_size: int = 100
    ) -> int:
        """
        Add text chunks to the vector store.
        
        Args:
            chunks: List of chunk dictionaries with 'id', 'content', and optional 'metadata'
            batch_size: Number of chunks to add at once
            
        Returns:
            Number of chunks added
        """
        if not self.is_available:
            logger.warning("Vector store not available. Chunks not added.")
            return 0
        
        logger.info(f"Adding {len(chunks)} chunks to vector store in batches of {batch_size}")
        
        count = 0
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            
            ids = [chunk.get("id", str(uuid.uuid4())) for chunk in batch]
            documents = [chunk.get("content", "") for chunk in batch]
            # Ensure metadata is never empty - ChromaDB requires non-empty dict
            metadatas = []
            for chunk in batch:
                meta = chunk.get("metadata", {})
                if not meta:
                    meta = {"source": "text", "index": i}
                metadatas.append(meta)
            
            try:
                self._collection.add(
                    ids=ids,
                    documents=documents,
                    metadatas=metadatas
                )
                count += len(batch)
                logger.debug(f"  Added batch {i//batch_size + 1}: {len(batch)} chunks")
            except Exception as e:
                logger.error(f"Failed to add batch to vector store: {e}")
        
        logger.info(f"Successfully added {count}/{len(chunks)} chunks to vector store")
        return count
    
    def add_chunk(
        self,
        chunk_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a single chunk to the vector store.
        
        Args:
            chunk_id: Unique chunk identifier
            content: Text content
            metadata: Optional metadata
            
        Returns:
            True if successful
        """
        if not self.is_available:
            return False
        
        try:
            self._collection.add(
                ids=[chunk_id],
                documents=[content],
                metadatas=[metadata or {}]
            )
            return True
        except Exception as e:
            logger.error(f"Failed to add chunk {chunk_id}: {e}")
            return False
    
    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar chunks.
        
        Args:
            query: Search query text
            top_k: Number of results to return
            filter_metadata: Optional metadata filter
            
        Returns:
            List of results with 'id', 'content', 'metadata', and 'distance'
        """
        if not self.is_available:
            logger.warning("Vector store not available. Returning empty results.")
            return []
        
        try:
            results = self._collection.query(
                query_texts=[query],
                n_results=top_k,
                where=filter_metadata
            )
            
            # Format results
            formatted = []
            if results and results.get("ids"):
                for i, chunk_id in enumerate(results["ids"][0]):
                    formatted.append({
                        "id": chunk_id,
                        "content": results["documents"][0][i] if results.get("documents") else "",
                        "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                        "distance": results["distances"][0][i] if results.get("distances") else 0
                    })
            
            return formatted
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    def search_by_entity(
        self,
        entity_id: str,
        entity_name: str,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for chunks mentioning an entity.
        
        Args:
            entity_id: Entity ID to search for
            entity_name: Entity name to search for
            top_k: Number of results
            
        Returns:
            List of relevant chunks
        """
        # Search by both ID and name for better coverage
        query = f"{entity_name} {entity_id.replace('_', ' ')}"
        return self.search(query, top_k=top_k)
    
    def search_by_location(
        self,
        location_id: str,
        location_name: str,
        top_k: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Search for chunks about a location.
        
        Args:
            location_id: Location ID
            location_name: Location name
            top_k: Number of results
            
        Returns:
            List of relevant chunks
        """
        query = f"{location_name} place setting location {location_id.replace('_', ' ')}"
        return self.search(query, top_k=top_k)
    
    def get_chunk(self, chunk_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a specific chunk by ID.
        
        Args:
            chunk_id: Chunk identifier
            
        Returns:
            Chunk data or None if not found
        """
        if not self.is_available:
            return None
        
        try:
            results = self._collection.get(ids=[chunk_id])
            if results and results.get("ids"):
                return {
                    "id": results["ids"][0],
                    "content": results["documents"][0] if results.get("documents") else "",
                    "metadata": results["metadatas"][0] if results.get("metadatas") else {}
                }
            return None
        except Exception as e:
            logger.error(f"Failed to get chunk {chunk_id}: {e}")
            return None
    
    def delete_chunk(self, chunk_id: str) -> bool:
        """
        Delete a chunk by ID.
        
        Args:
            chunk_id: Chunk to delete
            
        Returns:
            True if successful
        """
        if not self.is_available:
            return False
        
        try:
            self._collection.delete(ids=[chunk_id])
            return True
        except Exception as e:
            logger.error(f"Failed to delete chunk {chunk_id}: {e}")
            return False
    
    def clear(self) -> bool:
        """
        Clear all chunks from the collection.
        
        Returns:
            True if successful
        """
        if not self.is_available:
            return False
        
        try:
            # Recreate the collection
            self._client.delete_collection(self.collection_name)
            self._collection = self._client.create_collection(
                name=self.collection_name,
                metadata={"description": "Story text chunks for RAG"}
            )
            logger.info("Cleared vector store")
            return True
        except Exception as e:
            logger.error(f"Failed to clear vector store: {e}")
            return False
    
    def count(self) -> int:
        """
        Get the number of chunks in the store.
        
        Returns:
            Number of chunks
        """
        if not self.is_available:
            return 0
        
        try:
            return self._collection.count()
        except Exception as e:
            logger.error(f"Failed to count chunks: {e}")
            return 0
    
    def get_all_chunk_ids(self) -> List[str]:
        """
        Get all chunk IDs in the store.
        
        Returns:
            List of chunk IDs
        """
        if not self.is_available:
            return []
        
        try:
            results = self._collection.get()
            return results.get("ids", [])
        except Exception as e:
            logger.error(f"Failed to get chunk IDs: {e}")
            return []

