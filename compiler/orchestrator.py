"""
Main orchestrator for the Narrative-to-Engine Compiler.

Manages the complete pipeline from PDF input to JSON output.

Enhanced with:
- Quest spine tracking for full story coverage
- Context distribution to ensure all book content is used
- Scene integration for proper linking
- Coverage verification
"""

import asyncio
import json
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field

from compiler.config import get_config, CompilerConfig
from compiler.logging_config import get_logger, ProgressLogger
from compiler.database.models import init_db, get_session
from compiler.database.fragment_store import FragmentStore
from compiler.database.ontology_store import OntologyStore
from compiler.database.vector_store import VectorStore
from compiler.ingestion.pdf_parser import PDFParser
from compiler.ingestion.chunker import SemanticChunker
from compiler.ingestion.content_filter import ContentFilter
from compiler.agents import (
    EntityExtractorAgent,
    RelationshipMapperAgent,
    NarrativeArchitectAgent,
    RoomBuilderAgent,
    NPCSpawnerAgent,
    CombatDesignerAgent,
    LogicScripterAgent,
    FixerAgent,
    AccuracyVerifierAgent,
    AccuracyReport,
    # Visual Novel asset generation agents
    ImageGeneratorAgent,
    SoundGeneratorAgent,
    AssetCoherenceAgent,
)
from compiler.validation import (
    SceneGraphBuilder,
    ReachabilityChecker,
    TerminationChecker,
    ReferenceChecker,
    IssueTracker,
    IssueType,
    IssueSeverity
)
from compiler.stitcher import StoryAssembler, StoryOptimizer
from compiler.stitcher.integrator import SceneIntegrator, LinkingInfo

# Import new quest and context systems
from compiler.quest.spine import QuestSpine, QuestContext
from compiler.quest.tracker import QuestTracker
from compiler.context.chunk_index import ChunkIndex
from compiler.context.distributor import ContextDistributor

# Budget tracking
from compiler.budget import CompilerBudget, BudgetExceededError

logger = get_logger(__name__)


class PipelinePhase(Enum):
    """Pipeline execution phases."""
    INIT = auto()
    INGESTION = auto()
    ONTOLOGY = auto()
    NARRATIVE = auto()
    CONSTRUCTION = auto()
    INTEGRATION = auto()
    ACCURACY = auto()  # Source accuracy verification
    ASSET_GENERATION = auto()  # Visual Novel asset generation (images, sounds)
    VALIDATION = auto()
    REPAIR = auto()
    ASSEMBLY = auto()
    COMPLETE = auto()
    ERROR = auto()


@dataclass
class PipelineState:
    """Current state of the pipeline."""
    phase: PipelinePhase = PipelinePhase.INIT
    progress: float = 0.0
    current_task: str = ""
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


@dataclass
class CheckpointData:
    """Data saved in a checkpoint for pipeline resumption.
    
    Now includes source identification to prevent cross-book checkpoint collisions.
    """
    phase: str
    progress: float
    timestamp: str
    source_filename: str = ""  # Original source file name (e.g., "animal.pdf")
    source_hash: str = ""  # Hash of filename + content for unique identification
    full_text: str = ""
    chunks: List[Dict[str, Any]] = field(default_factory=list)
    ontology: Dict[str, Any] = field(default_factory=dict)
    narrative_structure: Dict[str, Any] = field(default_factory=dict)
    scenes: Dict[str, Any] = field(default_factory=dict)
    entity_names: Dict[str, str] = field(default_factory=dict)
    linking_info: Dict[str, Any] = field(default_factory=dict)
    stats: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "phase": self.phase,
            "progress": self.progress,
            "timestamp": self.timestamp,
            "source_filename": self.source_filename,
            "source_hash": self.source_hash,
            "full_text": self.full_text,
            "chunks": self.chunks,
            "ontology": self.ontology,
            "narrative_structure": self.narrative_structure,
            "scenes": self.scenes,
            "entity_names": self.entity_names,
            "linking_info": self.linking_info,
            "stats": self.stats
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CheckpointData":
        """Create from dictionary."""
        return cls(
            phase=data.get("phase", "INIT"),
            progress=data.get("progress", 0.0),
            timestamp=data.get("timestamp", ""),
            source_filename=data.get("source_filename", ""),
            source_hash=data.get("source_hash", ""),
            full_text=data.get("full_text", ""),
            chunks=data.get("chunks", []),
            ontology=data.get("ontology", {}),
            narrative_structure=data.get("narrative_structure", {}),
            scenes=data.get("scenes", {}),
            entity_names=data.get("entity_names", {}),
            linking_info=data.get("linking_info", {}),
            stats=data.get("stats", {})
        )
    
    def matches_source(self, source_hash: str) -> bool:
        """Check if this checkpoint matches the given source hash."""
        return self.source_hash == source_hash


class Orchestrator:
    """
    Main orchestrator for the compilation pipeline.
    
    Enhanced with:
    - Quest spine tracking for narrative coherence
    - Context distribution for full book coverage
    - Scene integration for proper linking
    - Coverage verification
    
    Manages the complete flow:
    1. PDF/Text ingestion and chunking
    2. Entity and relationship extraction
    3. Narrative structure generation with quest spine
    4. Scene construction with full context
    5. Scene integration (NPC/combat linking)
    6. Validation and repair
    7. Coverage verification
    8. Final assembly
    
    Example:
        orchestrator = Orchestrator()
        
        # From PDF
        result = await orchestrator.compile_pdf("book.pdf")
        
        # From text
        result = await orchestrator.compile_text("Story content...")
        
        # Save result
        if result["success"]:
            orchestrator.save_story(result["story"], "story.json")
    """
    
    def __init__(self, config: Optional[CompilerConfig] = None):
        """
        Initialize the orchestrator.
        
        Args:
            config: Optional configuration. Uses global config if not provided.
        """
        self.config = config or get_config()
        self.state = PipelineState()
        
        # Initialize database
        init_db()
        
        # Stores
        self._fragment_store: Optional[FragmentStore] = None
        self._ontology_store: Optional[OntologyStore] = None
        self._vector_store: Optional[VectorStore] = None
        
        # New: Context distribution
        self._context_distributor: Optional[ContextDistributor] = None
        self._chunk_index: Optional[ChunkIndex] = None
        
        # New: Quest tracking
        self._quest_spine: Optional[QuestSpine] = None
        self._quest_tracker: Optional[QuestTracker] = None
        
        # Agents
        self._entity_extractor: Optional[EntityExtractorAgent] = None
        self._relationship_mapper: Optional[RelationshipMapperAgent] = None
        self._narrative_architect: Optional[NarrativeArchitectAgent] = None
        self._room_builder: Optional[RoomBuilderAgent] = None
        self._npc_spawner: Optional[NPCSpawnerAgent] = None
        self._combat_designer: Optional[CombatDesignerAgent] = None
        self._logic_scripter: Optional[LogicScripterAgent] = None
        self._fixer: Optional[FixerAgent] = None
        self._accuracy_verifier: Optional[AccuracyVerifierAgent] = None
        
        # Scene integrator
        self._scene_integrator: Optional[SceneIntegrator] = None
        
        # Accuracy report
        self._accuracy_report: Optional[AccuracyReport] = None
        
        # Budget tracking
        self._budget: CompilerBudget = CompilerBudget(config=self.config.budget)
        
        # Validation
        self._issue_tracker = IssueTracker()
        
        # Data
        self._full_text: str = ""
        self._chunks: List[Dict[str, Any]] = []
        self._ontology: Dict[str, Any] = {}
        self._narrative_structure: Dict[str, Any] = {}
        self._scenes: Dict[str, Any] = {}
        
        # Entity name lookups for display
        self._entity_names: Dict[str, str] = {}
        
        # Linking info for scene integration
        self._linking_info: Dict[str, Any] = {}
        
        # Source tracking for checkpoints
        self._source_filename: str = ""

    
    # ==================== Checkpointing Methods ====================
    
    def _save_checkpoint(self, phase: str) -> None:
        """
        Save current pipeline state to checkpoint file.
        
        Checkpoints are saved with source identification so they can only be
        resumed for the same source file. The checkpoint filename includes
        the source hash.
        
        Args:
            phase: Current phase name for the checkpoint
        """
        if not self.config.checkpoint.enabled:
            return
        
        # Ensure source hash is set
        source_hash = self.config.checkpoint.source_hash or ""
        checkpoint_path = self.config.checkpoint.checkpoint_path
        
        try:
            checkpoint = CheckpointData(
                phase=phase,
                progress=self.state.progress,
                timestamp=datetime.now().isoformat(),
                source_filename=self._source_filename,
                source_hash=source_hash,
                full_text=self._full_text,
                chunks=self._chunks,
                ontology=self._ontology,
                narrative_structure=self._narrative_structure,
                scenes=self._scenes,
                entity_names=self._entity_names,
                linking_info=self._linking_info,
                stats=self.state.stats
            )
            
            # Ensure checkpoint directory exists
            checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write checkpoint atomically (write to temp then rename)
            temp_path = checkpoint_path.with_suffix('.tmp')
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(checkpoint.to_dict(), f, indent=2, ensure_ascii=False)
            
            # Rename to final path (atomic on most systems)
            temp_path.replace(checkpoint_path)
            
            logger.info(f"Checkpoint saved: {phase} ({self.state.progress*100:.0f}%) for '{self._source_filename}'")
            
        except Exception as e:
            logger.warning(f"Failed to save checkpoint: {e}")
    
    def _load_checkpoint(self) -> Optional[CheckpointData]:
        """
        Load checkpoint from file if it exists and matches current source.
        
        Checkpoints are source-aware: a checkpoint created for one book will
        not be loaded for a different book. Resume requires explicit --resume flag.
        
        Returns:
            CheckpointData if found, valid, and matches source (or explicit file provided)
            None otherwise
        """
        if not self.config.checkpoint.enabled:
            return None
        
        # Check if resume should be attempted
        if not self.config.checkpoint.should_resume():
            # Still check if checkpoint exists to inform user
            checkpoint_path = self.config.checkpoint.checkpoint_path
            if checkpoint_path.exists():
                try:
                    with open(checkpoint_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    checkpoint = CheckpointData.from_dict(data)
                    logger.info(f"Checkpoint found for '{checkpoint.source_filename}' (phase={checkpoint.phase}, "
                               f"progress={checkpoint.progress*100:.0f}%)")
                    logger.info("Use --resume to continue from checkpoint, or compilation will start fresh")
                except Exception:
                    pass
            return None
        
        checkpoint_path = self.config.checkpoint.checkpoint_path
        
        if not checkpoint_path.exists():
            if self.config.checkpoint.explicit_resume:
                logger.warning("--resume specified but no checkpoint found for this source")
                logger.info("Starting fresh compilation...")
            return None
        
        try:
            with open(checkpoint_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            checkpoint = CheckpointData.from_dict(data)
            
            # Validate checkpoint has meaningful data
            if not checkpoint.phase or not checkpoint.chunks:
                logger.warning("Checkpoint file exists but is invalid/empty")
                return None
            
            # If explicit checkpoint file provided, use it regardless of source match
            if self.config.checkpoint.explicit_checkpoint_file:
                logger.info(f"Loading explicit checkpoint file: {checkpoint_path}")
                logger.info(f"  Source: '{checkpoint.source_filename}'")
                logger.info(f"  Phase: {checkpoint.phase}, Progress: {checkpoint.progress*100:.0f}%")
                return checkpoint
            
            # Verify source hash matches (prevent cross-book checkpoint collision)
            current_hash = self.config.checkpoint.source_hash
            if current_hash and checkpoint.source_hash and checkpoint.source_hash != current_hash:
                logger.warning(f"Checkpoint is for different source: '{checkpoint.source_filename}'")
                logger.warning(f"  Checkpoint hash: {checkpoint.source_hash}, Current hash: {current_hash}")
                logger.info("Use --checkpoint-file to force resume from a specific checkpoint")
                return None
            
            logger.info(f"Found matching checkpoint: phase={checkpoint.phase}, "
                       f"progress={checkpoint.progress*100:.0f}%, "
                       f"source='{checkpoint.source_filename}'")
            
            return checkpoint
            
        except Exception as e:
            logger.warning(f"Failed to load checkpoint: {e}")
            return None
    
    def _restore_from_checkpoint(self, checkpoint: CheckpointData) -> None:
        """
        Restore pipeline state from checkpoint.
        
        Args:
            checkpoint: Checkpoint data to restore from
        """
        logger.info(f"Restoring from checkpoint: {checkpoint.phase}")
        
        self._full_text = checkpoint.full_text
        self._chunks = checkpoint.chunks
        self._ontology = checkpoint.ontology
        self._narrative_structure = checkpoint.narrative_structure
        self._scenes = checkpoint.scenes
        self._entity_names = checkpoint.entity_names
        self._linking_info = checkpoint.linking_info
        self.state.stats = checkpoint.stats
        self.state.progress = checkpoint.progress
        
        # Re-index chunks in vector store
        if self._chunks:
            try:
                self.vector_store.add_chunks(self._chunks)
                logger.info(f"Re-indexed {len(self._chunks)} chunks in vector store")
            except Exception as e:
                logger.warning(f"Failed to re-index chunks: {e}")
        
        # Rebuild entity name lookup
        for entity in self._ontology.get("entities", []):
            self._entity_names[entity["id"]] = entity.get("name", entity["id"])
        
        # Rebuild quest spine if we have narrative structure
        if self._narrative_structure.get("quest_spine"):
            self._quest_spine = self._narrative_structure["quest_spine"]
            self._quest_tracker = QuestTracker(self._quest_spine)
        
        # Initialize context distributor if we have enough data
        if self._chunks and self._ontology.get("entities"):
            try:
                self._initialize_context_distribution()
            except Exception as e:
                logger.warning(f"Failed to initialize context distribution from checkpoint: {e}")
        
        logger.info(f"Checkpoint restored successfully")
    
    def _clear_checkpoint(self) -> None:
        """Remove checkpoint file after successful completion."""
        if not self.config.checkpoint.enabled:
            return
        
        checkpoint_path = self.config.checkpoint.checkpoint_path
        
        if checkpoint_path.exists():
            try:
                checkpoint_path.unlink()
                logger.info("Checkpoint cleared after successful completion")
            except Exception as e:
                logger.warning(f"Failed to clear checkpoint: {e}")
    
    def _get_phase_from_name(self, phase_name: str) -> PipelinePhase:
        """Convert phase name string to PipelinePhase enum."""
        try:
            return PipelinePhase[phase_name]
        except KeyError:
            return PipelinePhase.INIT
    
    # ==================== Store Properties ====================
    
    @property
    def fragment_store(self) -> FragmentStore:
        if self._fragment_store is None:
            self._fragment_store = FragmentStore(get_session())
        return self._fragment_store
    
    @property
    def ontology_store(self) -> OntologyStore:
        if self._ontology_store is None:
            self._ontology_store = OntologyStore(get_session())
        return self._ontology_store
    
    @property
    def vector_store(self) -> VectorStore:
        if self._vector_store is None:
            self._vector_store = VectorStore(self.config.database.chroma_path)
        return self._vector_store
    
    def _update_state(
        self,
        phase: Optional[PipelinePhase] = None,
        progress: Optional[float] = None,
        task: Optional[str] = None
    ) -> None:
        """Update pipeline state."""
        if phase:
            old_phase = self.state.phase
            self.state.phase = phase
            if old_phase != phase:
                logger.info(f"")
                logger.info(f"{'='*60}")
                logger.info(f"PHASE: {phase.name}")
                logger.info(f"{'='*60}")
        if progress is not None:
            self.state.progress = progress
        if task:
            self.state.current_task = task
            pct = f"{self.state.progress*100:.0f}%"
            logger.info(f"[{pct}] {task}")
    
    def _log_phase_summary(self, phase_name: str, details: Dict[str, Any]) -> None:
        """Log a formatted phase summary box with processing details."""
        logger.info("")
        logger.info("=" * 60)
        logger.info(f"STARTING: {phase_name}")
        logger.info("=" * 60)
        for key, value in details.items():
            logger.info(f"  {key}: {value}")
        logger.info("")
    
    def _estimate_time(self, chunks: int, entities: int, task: str) -> str:
        """
        Estimate processing time based on historical rates.
        
        Args:
            chunks: Number of chunks to process
            entities: Number of entities to process
            task: Task type for rate lookup
            
        Returns:
            Human-readable time estimate
        """
        # Rough estimates per item (seconds) based on LLM response times
        RATES = {
            "entity_extraction": 60,      # ~60s per chunk (LLM call)
            "relationship_mapping": 30,   # ~30s per relationship batch
            "narrative_structure": 120,   # ~2 min for narrative
            "scene_construction": 45,     # ~45s per location scene
        }
        rate = RATES.get(task, 30)
        
        if task == "entity_extraction":
            total_seconds = chunks * rate
        elif task == "relationship_mapping":
            total_seconds = rate + (entities * 2)
        elif task == "narrative_structure":
            total_seconds = rate
        elif task == "scene_construction":
            total_seconds = entities * rate
        else:
            total_seconds = chunks * rate
        
        if total_seconds >= 3600:
            hours = total_seconds / 3600
            return f"~{hours:.1f} hours"
        elif total_seconds >= 60:
            minutes = total_seconds / 60
            return f"~{minutes:.0f} min"
        else:
            return f"~{total_seconds:.0f}s"
    
    async def compile_pdf(self, pdf_path: str | Path) -> Dict[str, Any]:
        """
        Compile a PDF into a playable story.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Compilation result with 'success', 'story', 'stats'
        """
        self.state = PipelineState(started_at=datetime.now())
        
        # Set source filename for checkpoint tracking
        pdf_path = Path(pdf_path)
        self._source_filename = pdf_path.name
        
        try:
            # Phase 1: Ingestion
            self._update_state(PipelinePhase.INGESTION, 0.0, "Parsing PDF...")
            
            parser = PDFParser()
            doc = parser.parse(pdf_path)
            
            if not doc:
                raise ValueError(f"Failed to parse PDF: {pdf_path}")
            
            # Set source hash for checkpoint naming (uses filename + content)
            self.config.checkpoint.set_source(self._source_filename, doc.full_text)
            
            return await self._compile_text(doc.full_text)
            
        except Exception as e:
            self.state.phase = PipelinePhase.ERROR
            self.state.errors.append(str(e))
            logger.error(f"Compilation failed: {e}")
            raise
    
    async def compile_text(self, text: str, source_filename: str = "text_input") -> Dict[str, Any]:
        """
        Compile text into a playable story.
        
        Args:
            text: Source text content
            source_filename: Name to identify this source (for checkpoint naming)
            
        Returns:
            Compilation result
        """
        self.state = PipelineState(started_at=datetime.now())
        
        # Set source tracking for checkpoints
        self._source_filename = source_filename
        self.config.checkpoint.set_source(source_filename, text)
        
        try:
            return await self._compile_text(text)
        except Exception as e:
            self.state.phase = PipelinePhase.ERROR
            self.state.errors.append(str(e))
            logger.error(f"Compilation failed: {e}")
            raise
    
    async def _compile_text(self, text: str) -> Dict[str, Any]:
        """Internal compilation logic with enhanced systems and checkpointing."""
        
        logger.info(f"Starting compilation of {len(text)} characters of text")
        logger.debug(f"First 200 chars: {text[:200]}...")
        
        # Check for existing checkpoint to resume from
        checkpoint = self._load_checkpoint()
        resume_phase = None
        
        if checkpoint:
            logger.info("")
            logger.info("=" * 60)
            logger.info("RESUMING FROM CHECKPOINT")
            logger.info("=" * 60)
            logger.info(f"Last completed phase: {checkpoint.phase}")
            logger.info(f"Progress: {checkpoint.progress*100:.0f}%")
            logger.info(f"Timestamp: {checkpoint.timestamp}")
            logger.info("")
            
            self._restore_from_checkpoint(checkpoint)
            resume_phase = checkpoint.phase
            
            # Determine which phase to continue from
            phase_order = ["INGESTION", "ONTOLOGY", "NARRATIVE", "CONSTRUCTION", 
                          "INTEGRATION", "VALIDATION", "REPAIR", "ASSEMBLY"]
            
            try:
                resume_idx = phase_order.index(resume_phase)
                logger.info(f"Skipping phases: {phase_order[:resume_idx+1]}")
            except ValueError:
                resume_idx = -1
        else:
            resume_idx = -1
        
        # Phase 1: Ingestion (Content Filtering + Chunking)
        if resume_phase not in ["ONTOLOGY", "NARRATIVE", "CONSTRUCTION", 
                                 "INTEGRATION", "VALIDATION", "REPAIR", "ASSEMBLY"]:
            self._update_state(PipelinePhase.INGESTION, 0.05, "Filtering irrelevant content (preface, author info, etc.)...")
            
            content_filter = ContentFilter(
                aggressive=False,  # Conservative filtering to not lose story content
                keep_prologue_epilogue=True,
                min_section_length=50
            )
            filter_result = content_filter.filter(text)
            
            if filter_result.reduction_percent > 5:
                logger.info(f"Content filter removed {filter_result.reduction_percent:.1f}% "
                           f"({filter_result.original_length - filter_result.filtered_length} chars)")
                for removed in filter_result.sections_removed[:3]:
                    logger.debug(f"  Removed: {removed}")
            
            # Use filtered text for compilation
            filtered_text = filter_result.filtered_text
            self._full_text = filtered_text
            self.state.stats["original_length"] = filter_result.original_length
            self.state.stats["filtered_length"] = filter_result.filtered_length
            
            # Phase 1b: Chunking (NO LIMITS)
            self._update_state(progress=0.1, task="Chunking text...")
            
            chunker = SemanticChunker(
                max_chunk_size=self.config.chunking.max_chunk_size,
                overlap=self.config.chunking.chunk_overlap
            )
            logger.debug(f"Chunker config: max_size={self.config.chunking.max_chunk_size}, overlap={self.config.chunking.chunk_overlap}")
            
            chunks = chunker.chunk(filtered_text)
            logger.info(f"Created {len(chunks)} text chunks from filtered content")
            
            # Store ALL chunks (no limit)
            self._chunks = [{"id": c.id, "content": c.content, "metadata": {"index": i}} for i, c in enumerate(chunks)]
            self.state.stats["chunk_count"] = len(self._chunks)
            
            for i, chunk in enumerate(self._chunks[:3]):
                logger.debug(f"  Chunk {i}: {len(chunk['content'])} chars - '{chunk['content'][:50]}...'")
            
            # Add ALL chunks to vector store
            self._update_state(progress=0.15, task="Indexing ALL chunks in vector store...")
            added = self.vector_store.add_chunks(self._chunks)
            logger.info(f"Indexed {added} chunks in vector store")
            
            # Save checkpoint after ingestion
            self._save_checkpoint("INGESTION")
        else:
            filtered_text = self._full_text
            logger.info(f"Skipping ingestion phase (restored {len(self._chunks)} chunks from checkpoint)")
        
        # Phase 2: Ontology Extraction (ALL chunks)
        if resume_phase not in ["NARRATIVE", "CONSTRUCTION", "INTEGRATION", 
                                 "VALIDATION", "REPAIR", "ASSEMBLY"]:
            self._update_state(PipelinePhase.ONTOLOGY, 0.2, "Extracting entities from ALL chunks...")
            
            # Log pre-extraction summary
            self._log_phase_summary("ONTOLOGY EXTRACTION", {
                "Total chunks to process": len(self._chunks),
                "Total text characters": f"{len(filtered_text):,}",
                "Avg chunk size": f"{len(filtered_text) // max(len(self._chunks), 1):,} chars",
                "Estimated time": self._estimate_time(len(self._chunks), 0, "entity_extraction"),
                "Processing": "Entity extraction → Relationship mapping"
            })
            
            await self._extract_ontology(filtered_text)
            
            # Build entity name lookup
            for entity in self._ontology.get("entities", []):
                self._entity_names[entity["id"]] = entity.get("name", entity["id"])
            
            # Save checkpoint after ontology extraction
            self._save_checkpoint("ONTOLOGY")
        else:
            logger.info(f"Skipping ontology phase (restored {len(self._ontology.get('entities', []))} entities from checkpoint)")
        
        # Phase 3: Narrative Structure with Quest Spine
        if resume_phase not in ["CONSTRUCTION", "INTEGRATION", "VALIDATION", "REPAIR", "ASSEMBLY"]:
            self._update_state(PipelinePhase.NARRATIVE, 0.35, "Building narrative structure with quest spine...")
            
            # Log entity breakdown before narrative structure
            entities = self._ontology.get("entities", [])
            entity_counts = {}
            for e in entities:
                t = e.get("type", "unknown")
                entity_counts[t] = entity_counts.get(t, 0) + 1
            
            self._log_phase_summary("NARRATIVE STRUCTURE", {
                "Total entities extracted": len(entities),
                "Characters": entity_counts.get("character", 0),
                "Locations": entity_counts.get("location", 0),
                "Enemies": entity_counts.get("enemy", 0),
                "Items": entity_counts.get("item", 0),
                "Concepts": entity_counts.get("concept", 0),
                "Relationships mapped": len(self._ontology.get("relationships", [])),
                "Estimated chapters": max(1, entity_counts.get("location", 0) // 2),
                "Estimated time": self._estimate_time(0, len(entities), "narrative_structure")
            })
            
            await self._build_narrative_structure_with_spine(filtered_text)
            
            # Initialize context distributor with quest spine
            self._update_state(progress=0.40, task="Initializing context distribution system...")
            self._initialize_context_distribution()
            
            # Save checkpoint after narrative structure
            self._save_checkpoint("NARRATIVE")
        else:
            logger.info(f"Skipping narrative phase (restored {len(self._narrative_structure.get('chapters', []))} chapters from checkpoint)")
            # Reinitialize context distributor from restored data
            if not self._context_distributor:
                self._initialize_context_distribution()
        
        # Compute entity counts for logging (needed even when resuming)
        entities = self._ontology.get("entities", [])
        entity_counts = {}
        for e in entities:
            t = e.get("type", "unknown")
            entity_counts[t] = entity_counts.get(t, 0) + 1
        
        # Phase 4: Scene Construction with Full Context
        if resume_phase not in ["INTEGRATION", "VALIDATION", "REPAIR", "ASSEMBLY"]:
            self._update_state(PipelinePhase.CONSTRUCTION, 0.45, "Constructing scenes with full context...")
            
            # Log scene construction estimates
            chapters = len(self._quest_spine.chapters) if self._quest_spine else 0
            locations = len(self._quest_spine.all_location_ids) if self._quest_spine else entity_counts.get("location", 0)
            characters = len(self._quest_spine.all_character_ids) if self._quest_spine else entity_counts.get("character", 0)
            enemies = len(self._quest_spine.all_enemy_ids) if self._quest_spine else entity_counts.get("enemy", 0)
            
            # Estimate scene counts
            estimated_room_scenes = locations * 3  # ~3 scenes per location (entry, exploration, exits)
            estimated_dialogue_scenes = characters * 5  # ~5 dialogue scenes per NPC
            estimated_combat_scenes = enemies * 3  # victory, defeat, trigger scenes per enemy
            total_estimated = estimated_room_scenes + estimated_dialogue_scenes + estimated_combat_scenes
            
            self._log_phase_summary("SCENE CONSTRUCTION", {
                "Chapters identified": chapters,
                "Locations to build": locations,
                "NPCs (dialogue scenes)": characters,
                "Enemies (combat scenes)": enemies,
                "Estimated room scenes": estimated_room_scenes,
                "Estimated dialogue scenes": estimated_dialogue_scenes,
                "Estimated combat scenes": estimated_combat_scenes,
                "Total estimated scenes": total_estimated,
                "Estimated time": self._estimate_time(locations + characters + enemies, 0, "scene_construction")
            })
            
            await self._construct_scenes_with_full_context()
            
            # Save checkpoint after scene construction
            self._save_checkpoint("CONSTRUCTION")
        else:
            logger.info(f"Skipping construction phase (restored {len(self._scenes)} scenes from checkpoint)")
        
        # Phase 5: Scene Integration
        if resume_phase not in ["VALIDATION", "REPAIR", "ASSEMBLY"]:
            self._update_state(PipelinePhase.INTEGRATION, 0.70, "Integrating scenes (NPC/combat linking)...")
            
            self._integrate_scenes()
            
            # Phase 5.5: Generate Endings (coherent with quest line)
            self._update_state(progress=0.73, task="Generating story endings based on quest line...")
            
            self._generate_quest_endings()
            
            # Save checkpoint after integration
            self._save_checkpoint("INTEGRATION")
        else:
            logger.info(f"Skipping integration phase (restored from checkpoint)")
        
        # Phase 6: Accuracy Verification
        if self.config.accuracy.enabled:
            self._update_state(PipelinePhase.ACCURACY, 0.73, "Verifying source accuracy...")
            self._accuracy_report = await self._verify_accuracy()
            
            # Log accuracy summary
            if self._accuracy_report:
                logger.info(f"")
                logger.info(f"{'='*60}")
                logger.info(f"ACCURACY VERIFICATION RESULTS")
                logger.info(f"{'='*60}")
                logger.info(f"  Overall Score: {self._accuracy_report.overall_score:.1%}")
                logger.info(f"  Dialogue Accuracy: {self._accuracy_report.dialogue_accuracy:.1%}")
                logger.info(f"  Scene Accuracy: {self._accuracy_report.scene_accuracy:.1%}")
                logger.info(f"  Entity Coverage: {self._accuracy_report.entity_coverage:.1%}")
                
                if self._accuracy_report.critical_issues:
                    logger.warning(f"  Critical Issues: {len(self._accuracy_report.critical_issues)}")
                    for issue in self._accuracy_report.critical_issues[:3]:
                        logger.warning(f"    - {issue}")
        else:
            logger.info("Skipping accuracy verification (disabled in config)")
        
        # Phase 7: Asset Generation (Visual Novel)
        if self.config.image_gen.enabled or self.config.sound_gen.enabled:
            self._update_state(PipelinePhase.ASSET_GENERATION, 0.75, "Generating Visual Novel assets...")
            await self._generate_vn_assets()
        else:
            logger.info("Skipping asset generation (disabled in config)")
        
        # Phase 8: Validation
        self._update_state(PipelinePhase.VALIDATION, 0.82, "Validating story graph...")
        
        validation_result = self._validate_story()
        
        # Phase 9: Repair (if needed)
        if not validation_result["valid"]:
            self._update_state(PipelinePhase.REPAIR, 0.85, "Repairing issues...")
            await self._repair_issues()
            
            # Re-validate
            validation_result = self._validate_story()
        
        # Phase 10: Assembly with Coverage Check
        self._update_state(PipelinePhase.ASSEMBLY, 0.90, "Assembling final story...")
        
        # Check coverage
        coverage_report = self._get_coverage_report()
        logger.info(f"Book coverage: {coverage_report['coverage_percent']:.1f}%")
        if coverage_report['coverage_percent'] < 80:
            logger.warning(f"Low coverage! {coverage_report['unused_chunks']} chunks not used in story")
        
        logger.info("Final assembly starting...")
        
        assembler = StoryAssembler()
        assembly_result = assembler.assemble(self._scenes)
        
        logger.info(f"Assembly result: valid={assembly_result['valid']}, stats={assembly_result.get('stats', {})}")
        
        # Optimize
        logger.info("Running story optimizer...")
        optimizer = StoryOptimizer()
        optimized_story = optimizer.optimize(assembly_result["story"])
        
        # Complete
        self.state.phase = PipelinePhase.COMPLETE
        self.state.progress = 1.0
        self.state.completed_at = datetime.now()
        
        duration = (self.state.completed_at - self.state.started_at).total_seconds()
        
        logger.info("")
        logger.info("=" * 60)
        logger.info("COMPILATION COMPLETE")
        logger.info("=" * 60)
        logger.info(f"Duration: {duration:.1f} seconds")
        logger.info(f"Scenes created: {self.state.stats.get('scene_count', 0)}")
        logger.info(f"Entities extracted: {self.state.stats.get('entity_count', 0)}")
        logger.info(f"Relationships mapped: {self.state.stats.get('relationship_count', 0)}")
        logger.info(f"Book coverage: {coverage_report['coverage_percent']:.1f}%")
        logger.info(f"Success: {assembly_result['valid']}")
        
        # Log budget summary
        logger.info(self._budget.get_summary())
        
        if assembly_result.get("issues"):
            logger.warning(f"Remaining issues: {len(assembly_result['issues'])}")
        
        # Clear checkpoint on successful completion
        if assembly_result["valid"]:
            self._clear_checkpoint()
        
        return {
            "success": assembly_result["valid"],
            "story": optimized_story,
            "stats": {
                **self.state.stats,
                **assembly_result["stats"],
                "duration_seconds": duration,
                "coverage": coverage_report,
                "accuracy_report": self._accuracy_report.to_dict() if self._accuracy_report else None,
                "budget": self._budget.to_dict()
            },
            "issues": assembly_result["issues"],
            "warnings": self.state.warnings
        }
    
    async def _extract_ontology(self, text: str) -> None:
        """Extract entities and relationships from ALL chunks."""
        logger.info("Starting ontology extraction...")
        
        # Create ontology
        ontology = self.ontology_store.create_ontology(text[:10000])
        logger.debug(f"Created ontology record with ID: {ontology.id}")
        
        # Extract entities from ALL chunks (no limit)
        logger.info("Initializing Entity Extractor Agent...")
        self._entity_extractor = EntityExtractorAgent()
        
        # Process ALL chunks (removed the [:50] limit)
        chunks_to_process = self._chunks
        logger.info(f"Extracting entities from ALL {len(chunks_to_process)} chunks...")
        
        entity_result = await self._entity_extractor.extract_from_chunks(chunks_to_process)
        
        if entity_result.success:
            entities = entity_result.data.get("entities", [])
            logger.info(f"Extracted {len(entities)} entities")
            
            # Log entity breakdown by type
            entity_types = {}
            for e in entities:
                etype = e.get("type", "unknown")
                entity_types[etype] = entity_types.get(etype, 0) + 1
            for etype, count in entity_types.items():
                logger.debug(f"  - {etype}: {count} entities")
            
            self.ontology_store.import_entities_from_dict(ontology.id, entities)
            self._ontology["entities"] = entities
            self.state.stats["entity_count"] = len(entities)
        else:
            logger.warning(f"Entity extraction failed: {entity_result.error}")
            self._ontology["entities"] = []
        
        # Extract relationships
        self._update_state(progress=0.3, task="Mapping relationships between entities...")
        
        logger.info("Initializing Relationship Mapper Agent...")
        self._relationship_mapper = RelationshipMapperAgent()
        
        entities_for_rel = self._ontology.get("entities", [])
        # Use more context chunks (no limit)
        context_chunks = [c["content"] for c in self._chunks]
        logger.info(f"Mapping relationships for {len(entities_for_rel)} entities using ALL {len(context_chunks)} context chunks...")
        
        rel_result = await self._relationship_mapper.map_for_ontology(entities_for_rel, context_chunks)
        
        if rel_result.success:
            relationships = rel_result.data.get("relationships", [])
            logger.info(f"Mapped {len(relationships)} relationships")
            
            # Log relationship types
            rel_types = {}
            for r in relationships:
                rtype = r.get("type", "unknown")
                rel_types[rtype] = rel_types.get(rtype, 0) + 1
            for rtype, count in rel_types.items():
                logger.debug(f"  - {rtype}: {count} relationships")
            
            self.ontology_store.import_relationships_from_dict(ontology.id, relationships)
            self._ontology["relationships"] = relationships
            self.state.stats["relationship_count"] = len(relationships)
        else:
            logger.warning(f"Relationship mapping failed: {rel_result.error}")
            self._ontology["relationships"] = []
    
    async def _build_narrative_structure_with_spine(self, text: str) -> None:
        """Build narrative structure with quest spine for full coverage."""
        logger.info("Building narrative structure with quest spine...")
        
        logger.info("Initializing Narrative Architect Agent...")
        self._narrative_architect = NarrativeArchitectAgent()
        
        # Group entities by type
        entities_by_type = {}
        for entity in self._ontology.get("entities", []):
            etype = entity.get("type", "concept")
            if etype not in entities_by_type:
                entities_by_type[etype] = []
            entities_by_type[etype].append(entity)
        
        logger.debug(f"Entities grouped by type:")
        for etype, ents in entities_by_type.items():
            logger.debug(f"  - {etype}: {len(ents)}")
        
        # Use FULL text (no truncation) and all chunks
        logger.info(f"Creating narrative structure from FULL text ({len(text)} chars)...")
        
        result = await self._narrative_architect.create_structure(
            full_text=text,  # Full text, not truncated
            chunks=self._chunks,  # All chunks
            entities_by_type=entities_by_type,
            relationships=self._ontology.get("relationships", [])
        )
        
        if result.success:
            self._narrative_structure = result.data
            chapters = result.data.get("chapters", [])
            self.state.stats["chapter_count"] = len(chapters)
            
            # Get quest spine from result
            self._quest_spine = result.data.get("quest_spine")
            if self._quest_spine:
                self._quest_tracker = QuestTracker(self._quest_spine)
                logger.info(f"Quest spine created with {len(self._quest_spine.chapters)} chapters")
                
                # Log coverage stats
                coverage = self._quest_spine.get_coverage_stats([c["id"] for c in self._chunks])
                logger.info(f"Quest spine chunk coverage: {coverage['coverage_percent']:.1f}%")
            
            logger.info(f"Created narrative with {len(chapters)} chapters")
            for i, chapter in enumerate(chapters):
                chapter_enemies = chapter.get('enemies', [])
                logger.debug(f"  Chapter {i+1}: {chapter.get('title', 'Untitled')} "
                           f"(locations: {len(chapter.get('locations', []))}, "
                           f"characters: {len(chapter.get('characters', []))}, "
                           f"enemies: {len(chapter_enemies)})")
        else:
            logger.warning(f"Narrative structure creation failed: {result.error}")
            self._narrative_structure = {"chapters": []}
    
    def _initialize_context_distribution(self) -> None:
        """Initialize the context distribution system."""
        entities = self._ontology.get("entities", [])
        relationships = self._ontology.get("relationships", [])
        
        self._context_distributor = ContextDistributor(
            chunks=self._chunks,
            entities=entities,
            quest_spine=self._quest_spine,
            relationships=relationships
        )
        
        # Build chunk index for fast lookups
        self._chunk_index = ChunkIndex()
        self._chunk_index.build_index(self._chunks, entities)
        
        logger.info(f"Context distributor initialized")
        index_report = self._chunk_index.get_coverage_report()
        logger.debug(f"  Chunk index coverage: {index_report['coverage_percent']:.1f}%")
    
    async def _construct_scenes_with_full_context(self) -> None:
        """Construct scenes with full context from book."""
        logger.info("Starting scene construction with full context...")
        
        # Initialize scenes with config
        self._scenes = {
            "config": {
                "colors": {
                    "dialogue": "cyan",
                    "combat": "red",
                    "choices": "green",
                    "effects": "yellow",
                    "system": "white",
                    "error": "red",
                    "success": "green",
                    "spooky": "magenta",
                    "treasure": "yellow"
                }
            }
        }
        
        # Initialize agents
        logger.info("Initializing construction agents...")
        self._room_builder = RoomBuilderAgent()
        logger.debug("  - Room Builder Agent initialized")
        self._npc_spawner = NPCSpawnerAgent()
        logger.debug("  - NPC Spawner Agent initialized")
        self._combat_designer = CombatDesignerAgent()
        logger.debug("  - Combat Designer Agent initialized")
        
        # Get entities from ontology
        locations = [e for e in self._ontology.get("entities", []) if e.get("type") == "location"]
        characters = [e for e in self._ontology.get("entities", []) if e.get("type") == "character"]
        enemies = [e for e in self._ontology.get("entities", []) if e.get("type") == "enemy"]
        
        logger.info(f"Found {len(locations)} locations, {len(characters)} characters, {len(enemies)} enemies")
        
        # Build name lookups
        npc_names = {c["id"]: c.get("name", c["id"]) for c in characters}
        enemy_names = {e["id"]: e.get("name", e["id"]) for e in enemies}
        
        if not locations:
            logger.warning("No locations found in ontology, creating default starting area")
            locations = [{"id": "start_area", "name": "Starting Area", "type": "location"}]
        
        # Track location -> scene mapping for linking
        location_to_scene: Dict[str, str] = {}
        npc_to_dialogue: Dict[str, str] = {}
        enemy_to_combat: Dict[str, Dict[str, Any]] = {}
        
        # Build scenes for each location
        total_locations = len(locations)
        
        for i, location in enumerate(locations):
            loc_id = location["id"]
            loc_name = location.get('name', loc_id)
            progress = 0.45 + (0.20 * (i / total_locations))
            self._update_state(progress=progress, task=f"Building location: {loc_name}")
            
            logger.info(f"")
            logger.info(f"--- Location {i+1}/{len(locations)}: {loc_name} ---")
            
            # Get FULL context from context distributor (no limit)
            if self._context_distributor:
                loc_context = self._context_distributor.get_location_context(loc_id)
                full_context = loc_context.full_context
                npcs_here = loc_context.npcs_here
                enemies_here = loc_context.enemies_here
                connected = loc_context.connected_locations
                quest_context = loc_context.quest_context
                
                logger.debug(f"  Context from distributor: {loc_context.chunk_count} chunks, {len(full_context)} chars")
            else:
                # Fallback to vector store search (with higher limit)
                context_results = self.vector_store.search_by_location(loc_id, loc_name, top_k=20)
                full_context = "\n".join([r["content"] for r in context_results])
                npcs_here = [c["id"] for c in self._find_characters_at_location(loc_id, characters)]
                enemies_here = self._find_enemies_at_location(loc_id, enemies)
                connected = self._find_connected_locations(loc_id)
                quest_context = None
            
            logger.debug(f"  NPCs here: {npcs_here or 'none'}")
            logger.debug(f"  Enemies here: {enemies_here or 'none'}")
            logger.debug(f"  Connected: {connected or 'none'}")
            
            # Build room with NPC and enemy hints
            logger.info(f"  Calling Room Builder for {loc_name}...")
            room_result = await self._room_builder.build_for_location(
                location_id=loc_id,
                location_data=location,
                full_context=full_context,
                connected_locations=connected,
                npcs_to_link=npcs_here,
                enemies_to_link=enemies_here,
                npc_names=npc_names,
                enemy_names=enemy_names,
                items=[],
                chapter=self._get_chapter_for_location(loc_id),
                quest_context=quest_context
            )
            
            first_location_scene = None
            if room_result.success:
                scenes_created = room_result.data.get("scenes", [])
                logger.info(f"  Room Builder created {len(scenes_created)} scenes")
                
                for scene in scenes_created:
                    scene_id = scene["id"]
                    self._scenes[scene_id] = {
                        "title": scene.get("title"),
                        "description": scene["description"],
                        "choices": scene["choices"]
                    }
                    logger.debug(f"    + Scene: {scene_id}")
                    
                    if first_location_scene is None:
                        first_location_scene = scene_id
                        location_to_scene[loc_id] = scene_id
            else:
                logger.warning(f"  Room Builder failed for {loc_name}: {room_result.error}")
            
            # Determine return scene for NPCs/combat
            return_scene_id = first_location_scene or f"{loc_id}_main"
            if return_scene_id not in self._scenes:
                for scene_id in self._scenes.keys():
                    if scene_id.startswith(loc_id) and scene_id not in ["config", "start", "end"]:
                        return_scene_id = scene_id
                        break
            
            logger.debug(f"  Return scene for {loc_name}: {return_scene_id}")
            
            # Build NPC dialogues with full context
            for char_id in npcs_here:
                char = next((c for c in characters if c["id"] == char_id), None)
                if not char:
                    continue
                
                char_name = char.get('name', char_id)
                logger.info(f"  Spawning NPC: {char_name}...")
                
                # Get FULL context for this NPC
                if self._context_distributor:
                    char_context = self._context_distributor.get_character_context(
                        char_id, return_scene_id
                    )
                    npc_full_context = char_context.full_context
                    npc_quest_context = char_context.quest_context
                else:
                    npc_full_context = full_context
                    npc_quest_context = None
                
                npc_result = await self._npc_spawner.spawn_npc(
                    character_id=char_id,
                    character_data=char,
                    return_scene_id=return_scene_id,
                    full_context=npc_full_context,
                    relationships=self._get_relationships_for(char_id),
                    chapter=self._get_chapter_for_location(loc_id),
                    quest_context=npc_quest_context
                )
                
                if npc_result.success:
                    dialogue_scenes = npc_result.data.get("dialogue_scenes", [])
                    logger.info(f"    NPC Spawner created {len(dialogue_scenes)} dialogue scenes")
                    
                    for scene in dialogue_scenes:
                        scene_id = scene["id"]
                        self._scenes[scene_id] = {
                            "title": scene.get("title"),
                            "description": scene["description"],
                            "choices": scene["choices"]
                        }
                        logger.debug(f"      + Dialogue: {scene_id}")
                        
                        # Track first dialogue scene
                        if char_id not in npc_to_dialogue:
                            npc_to_dialogue[char_id] = scene_id
                else:
                    logger.warning(f"    NPC Spawner failed for {char_name}: {npc_result.error}")
            
            # Build combat encounters with full context
            for enemy_id in enemies_here:
                enemy = next((e for e in enemies if e["id"] == enemy_id), None)
                if not enemy:
                    continue
                
                enemy_name = enemy.get('name', enemy_id)
                logger.info(f"  Designing combat for: {enemy_name}...")
                
                # Get FULL context for this enemy
                if self._context_distributor:
                    enemy_context = self._context_distributor.get_enemy_context(
                        enemy_id, return_scene_id
                    )
                    enemy_full_context = enemy_context.full_context
                    enemy_quest_context = enemy_context.quest_context
                else:
                    enemy_full_context = full_context
                    enemy_quest_context = None
                
                combat_result = await self._combat_designer.design_combat(
                    enemy_id=enemy_id,
                    enemy_data=enemy,
                    trigger_scene_id=return_scene_id,  # Actual scene, not hardcoded
                    full_context=enemy_full_context,
                    continuation_scene_id=return_scene_id,
                    difficulty=self._get_difficulty_for_enemy(enemy_id),
                    chapter=self._get_chapter_for_location(loc_id),
                    quest_context=enemy_quest_context
                )
                
                if combat_result.success:
                    victory_scenes = combat_result.data.get("victory_scenes", [])
                    defeat_scenes = combat_result.data.get("defeat_scenes", [])
                    encounters = combat_result.data.get("combat_encounters", [])
                    
                    logger.info(f"    Created {len(victory_scenes)} victory + {len(defeat_scenes)} defeat scenes")
                    
                    for scene in victory_scenes + defeat_scenes:
                        self._scenes[scene["id"]] = scene
                    
                    # Track combat info for integration
                    if encounters:
                        enemy_to_combat[enemy_id] = {
                            "trigger_text": encounters[0].get("trigger_choice_text", f"Fight {enemy_name}!"),
                            "combat_stats": encounters[0].get("enemy", {}),
                            "victory_scene": f"victory_{enemy_id}",
                            "defeat_scene": f"defeat_{enemy_id}"
                        }
                else:
                    logger.warning(f"    Combat design failed for {enemy_name}: {combat_result.error}")
        
        # Store linking info for integration phase
        self._linking_info = {
            "location_to_scene": location_to_scene,
            "npc_to_dialogue": npc_to_dialogue,
            "enemy_to_combat": enemy_to_combat,
            "npc_names": npc_names,
            "enemy_names": enemy_names
        }
        
        # Ensure start scene exists
        self._create_start_scene(locations)
        
        total_scenes = len(self._scenes) - 1  # Exclude config
        self.state.stats["scene_count"] = total_scenes
        logger.info(f"")
        logger.info(f"Scene construction complete: {total_scenes} scenes created")
    
    def _integrate_scenes(self) -> None:
        """Integrate scenes using the scene integrator."""
        logger.info("Integrating scenes...")
        
        self._scene_integrator = SceneIntegrator()
        
        # Build linking info
        linking_info = LinkingInfo(
            location_to_first_scene=self._linking_info.get("location_to_scene", {}),
            npc_to_entry_dialogue=self._linking_info.get("npc_to_dialogue", {}),
            enemy_to_combat=self._linking_info.get("enemy_to_combat", {}),
            location_npcs=self._build_location_to_npcs(),
            location_enemies=self._build_location_to_enemies(),
            npc_locations=self._build_npc_locations(),
            enemy_locations=self._build_enemy_locations()
        )
        
        # Integrate
        self._scenes = self._scene_integrator.integrate(
            scenes=self._scenes,
            linking_info=linking_info,
            entity_names=self._entity_names
        )
        
        # Fix any remaining dangling references
        self._fix_all_dangling_references()
        
        logger.info(f"Scene integration complete")
    
    def _generate_quest_endings(self) -> None:
        """
        Generate story endings coherent with the quest line.
        
        Creates:
        - Victory ending (main quest completed)
        - Defeat ending (player fails)
        - Links appropriate scenes to endings
        """
        logger.info("Generating quest-coherent endings...")
        
        # Get the final chapter and quest step
        final_chapter = None
        final_quest_step = None
        story_title = "The Adventure"
        
        if self._quest_spine:
            story_title = self._quest_spine.title
            if self._quest_spine.chapters:
                final_chapter = self._quest_spine.chapters[-1]
            if self._quest_spine.main_quest_steps:
                final_quest_step = self._quest_spine.main_quest_steps[-1]
        
        # Build ending context from quest spine
        if final_chapter:
            ending_location = final_chapter.title
            ending_enemies = [self._entity_names.get(e, e) for e in final_chapter.enemy_ids[:1]]
            ending_characters = [self._entity_names.get(c, c) for c in final_chapter.character_ids[:2]]
        else:
            ending_location = "the final destination"
            ending_enemies = []
            ending_characters = []
        
        main_antagonist = ending_enemies[0] if ending_enemies else "the darkness"
        
        # Create victory ending
        victory_text = f"Congratulations! You have completed {story_title}. "
        if final_quest_step:
            victory_text += f"After {final_quest_step.description.lower() if final_quest_step.description else 'your epic journey'}, "
        victory_text += f"peace has been restored to {ending_location}. "
        if ending_characters:
            victory_text += f"{' and '.join(ending_characters)} will remember your heroic deeds. "
        victory_text += "Your legend will be told for generations to come."
        
        self._scenes["end"] = {
            "title": "Victory - The End",
            "description": {
                "text": victory_text,
                "color": "success"
            },
            "choices": []  # Terminal scene - no choices
        }
        
        # Create defeat ending
        defeat_text = f"Your journey has come to a tragic end. "
        defeat_text += f"{main_antagonist.title() if isinstance(main_antagonist, str) else 'The enemy'} has proven too powerful. "
        defeat_text += f"Perhaps another hero will rise to complete what you could not..."
        
        self._scenes["game_over"] = {
            "title": "Defeat - Game Over",
            "description": {
                "text": defeat_text,
                "color": "error"
            },
            "choices": [
                {"text": "Try again from the beginning", "next_scene": "start"}
            ]
        }
        
        # Link combat defeat scenes to game_over
        # Link combat victory scenes in final chapter to end
        endings_linked = 0
        
        for scene_id, scene in list(self._scenes.items()):
            if scene_id in ["config", "start", "end", "game_over"]:
                continue
            
            if not isinstance(scene, dict):
                continue
            
            # Link defeat scenes to game_over
            if scene_id.startswith("defeat_") or scene_id.endswith("_failure"):
                choices = scene.get("choices", [])
                if not choices:
                    scene["choices"] = [{"text": "Accept your fate", "next_scene": "game_over"}]
                    endings_linked += 1
                elif all(c.get("next_scene") == "end" or not c.get("next_scene") for c in choices):
                    # Replace 'end' references with game_over for defeat scenes
                    for choice in choices:
                        if choice.get("next_scene") == "end" or not choice.get("next_scene"):
                            choice["next_scene"] = "game_over"
                    endings_linked += 1
            
            # Link victory scenes to victory ending
            if scene_id.startswith("victory_") or scene_id.endswith("_success"):
                choices = scene.get("choices", [])
                has_continue = any(c.get("text", "").lower() in ["continue", "continue the adventure", "proceed"] for c in choices)
                
                # Check if this is a final chapter victory
                is_final_victory = False
                if final_chapter:
                    # Check if scene is related to final chapter enemies
                    for enemy_id in final_chapter.enemy_ids:
                        enemy_name = self._entity_names.get(enemy_id, enemy_id)
                        if enemy_id in scene_id or enemy_name.lower().replace(" ", "_") in scene_id:
                            is_final_victory = True
                            break
                
                if is_final_victory:
                    # This is the final boss victory - link to end
                    if not choices:
                        scene["choices"] = [{"text": "Claim your victory", "next_scene": "end"}]
                        endings_linked += 1
                    else:
                        # Add an ending choice
                        scene["choices"].append({"text": "Your quest is complete", "next_scene": "end"})
                        endings_linked += 1
        
        # Find scenes that should link to end (last location in final chapter)
        if final_chapter and final_chapter.location_ids:
            final_location_id = final_chapter.location_ids[-1]
            for scene_id, scene in self._scenes.items():
                if scene_id in ["config", "start", "end", "game_over"]:
                    continue
                if not isinstance(scene, dict):
                    continue
                
                # If this is a scene in the final location, add end option
                if final_location_id in scene_id:
                    choices = scene.get("choices", [])
                    has_end = any(c.get("next_scene") == "end" for c in choices)
                    if not has_end and choices:
                        # Add a "complete journey" option
                        scene["choices"].append({
                            "text": "Your journey ends here",
                            "next_scene": "end"
                        })
                        endings_linked += 1
        
        # Ensure at least some scenes link to endings
        if endings_linked == 0:
            # Strategy 1: Add end option to ALL victory scenes (not just final chapter)
            for scene_id, scene in self._scenes.items():
                if scene_id.startswith("victory_") and isinstance(scene, dict):
                    choices = scene.get("choices", [])
                    has_end = any(c.get("next_scene") == "end" for c in choices)
                    if not has_end:
                        scene["choices"] = choices + [{
                            "text": "Your quest is complete",
                            "next_scene": "end"
                        }]
                        endings_linked += 1
            
            # Strategy 2: Find the last location scene and add ending
            if endings_linked == 0:
                location_scenes = [sid for sid in self._scenes.keys() 
                                if not sid.startswith("dialogue_") 
                                and not sid.startswith("victory_") 
                                and not sid.startswith("defeat_")
                                and sid not in ["config", "start", "end", "game_over"]]
                
                if location_scenes:
                    last_location = location_scenes[-1]
                    if last_location in self._scenes:
                        scene = self._scenes[last_location]
                        if isinstance(scene, dict):
                            choices = scene.get("choices", [])
                            scene["choices"] = choices + [{
                                "text": "End your adventure here",
                                "next_scene": "end"
                            }]
                            endings_linked += 1
        
        logger.info(f"Created ending scenes and linked {endings_linked} scenes to endings")
    
    def _build_location_to_npcs(self) -> Dict[str, List[str]]:
        """Build mapping of location -> NPC IDs."""
        result: Dict[str, List[str]] = {}
        for rel in self._ontology.get("relationships", []):
            if rel.get("type") == "located_at":
                source = rel.get("source", "")
                target = rel.get("target", "")
                # Check if source is a character
                entity = next((e for e in self._ontology.get("entities", []) if e["id"] == source), None)
                if entity and entity.get("type") == "character":
                    if target not in result:
                        result[target] = []
                    if source not in result[target]:
                        result[target].append(source)
        return result
    
    def _build_location_to_enemies(self) -> Dict[str, List[str]]:
        """Build mapping of location -> enemy IDs."""
        result: Dict[str, List[str]] = {}
        for rel in self._ontology.get("relationships", []):
            if rel.get("type") == "located_at":
                source = rel.get("source", "")
                target = rel.get("target", "")
                # Check if source is an enemy
                entity = next((e for e in self._ontology.get("entities", []) if e["id"] == source), None)
                if entity and entity.get("type") == "enemy":
                    if target not in result:
                        result[target] = []
                    if source not in result[target]:
                        result[target].append(source)
        return result
    
    def _build_npc_locations(self) -> Dict[str, str]:
        """Build mapping of NPC ID -> location ID."""
        result: Dict[str, str] = {}
        for rel in self._ontology.get("relationships", []):
            if rel.get("type") == "located_at":
                source = rel.get("source", "")
                target = rel.get("target", "")
                entity = next((e for e in self._ontology.get("entities", []) if e["id"] == source), None)
                if entity and entity.get("type") == "character":
                    result[source] = target
        return result
    
    def _build_enemy_locations(self) -> Dict[str, str]:
        """Build mapping of enemy ID -> location ID."""
        result: Dict[str, str] = {}
        for rel in self._ontology.get("relationships", []):
            if rel.get("type") == "located_at":
                source = rel.get("source", "")
                target = rel.get("target", "")
                entity = next((e for e in self._ontology.get("entities", []) if e["id"] == source), None)
                if entity and entity.get("type") == "enemy":
                    result[source] = target
        return result
    
    def _find_enemies_at_location(self, location_id: str, enemies: List[Dict]) -> List[str]:
        """Find enemies at a location."""
        enemy_ids = set()
        for rel in self._ontology.get("relationships", []):
            if rel["type"] == "located_at" and rel["target"] == location_id:
                enemy_ids.add(rel["source"])
        return [e["id"] for e in enemies if e["id"] in enemy_ids]
    
    def _get_chapter_for_location(self, location_id: str) -> str:
        """Get chapter name for a location."""
        if self._quest_spine:
            chapter = self._quest_spine.get_chapter_for_location(location_id)
            if chapter:
                return chapter.title
        
        # Fallback: check narrative structure
        for chapter in self._narrative_structure.get("chapters", []):
            if location_id in chapter.get("locations", []):
                return chapter.get("title", "")
        return ""
    
    def _get_difficulty_for_enemy(self, enemy_id: str) -> str:
        """Determine combat difficulty for an enemy."""
        # Could be based on chapter progression or enemy properties
        enemy = next((e for e in self._ontology.get("entities", []) if e["id"] == enemy_id), None)
        if enemy:
            props = enemy.get("properties", {})
            if props.get("boss"):
                return "boss"
            if props.get("difficulty"):
                return props["difficulty"]
        return "medium"
    
    def _create_start_scene(self, locations: List[Dict]) -> None:
        """Create start scene if needed."""
        if "start" in self._scenes:
            return
        
        first_location = locations[0]["id"] if locations else "main"
        
        # Find the first scene for the first location
        next_scene = "end"
        
        possible_patterns = [
            f"{first_location}_entrance",
            f"{first_location}_main",
            f"{first_location}_start",
            first_location,
        ]
        
        for pattern in possible_patterns:
            if pattern in self._scenes:
                next_scene = pattern
                break
        
        if next_scene == "end":
            for scene_id in self._scenes.keys():
                if scene_id.startswith(first_location) and scene_id not in ["config", "start", "end"]:
                    next_scene = scene_id
                    break
        
        if next_scene == "end":
            for scene_id in self._scenes.keys():
                if scene_id not in ["config", "start", "end"]:
                    next_scene = scene_id
                    break
        
        logger.info(f"Creating start scene (links to: {next_scene})")
        
        self._scenes["start"] = {
            "title": "Beginning",
            "description": {
                "text": "Your adventure begins...",
                "color": "dialogue"
            },
            "choices": [
                {"text": "Begin your journey", "next_scene": next_scene}
            ]
        }
    
    def _fix_all_dangling_references(self) -> None:
        """Fix all dangling scene references across the entire story."""
        valid_scene_ids = set(self._scenes.keys()) | {"start", "end"}
        fixed_count = 0
        
        logger.info("Fixing dangling scene references...")
        
        for scene_id, scene in self._scenes.items():
            if scene_id == "config" or not isinstance(scene, dict):
                continue
            
            for choice in scene.get("choices", []):
                # Fix next_scene
                next_scene = choice.get("next_scene", "")
                if next_scene and next_scene not in valid_scene_ids:
                    new_target = self._find_similar_scene(next_scene, valid_scene_ids)
                    choice["next_scene"] = new_target
                    fixed_count += 1
                    logger.debug(f"  Fixed: {scene_id} -> {next_scene} => {new_target}")
                
                # Fix success/failure for combat
                for key in ["success", "failure"]:
                    target = choice.get(key, "")
                    if target and target not in valid_scene_ids:
                        new_target = self._find_similar_scene(target, valid_scene_ids)
                        choice[key] = new_target
                        fixed_count += 1
        
        if fixed_count > 0:
            logger.info(f"  Fixed {fixed_count} dangling references")
    
    def _find_similar_scene(self, target: str, valid_ids: set) -> str:
        """Find a similar scene ID or return 'end' as fallback."""
        # Try prefix match
        prefix = target.rsplit("_", 1)[0] if "_" in target else target
        for valid_id in valid_ids:
            if valid_id.startswith(prefix) and valid_id not in ["config", "start"]:
                return valid_id
        
        # Try to find any scene with similar words
        target_words = set(target.lower().split("_"))
        for valid_id in valid_ids:
            valid_words = set(valid_id.lower().split("_"))
            if target_words & valid_words:
                if valid_id not in ["config", "start"]:
                    return valid_id
        
        return "end"
    
    def _get_coverage_report(self) -> Dict[str, Any]:
        """Get book coverage report."""
        if self._context_distributor:
            return self._context_distributor.get_coverage_report()
        
        # Fallback basic report
        return {
            "total_chunks": len(self._chunks),
            "used_chunks": len(self._chunks),
            "unused_chunks": 0,
            "coverage_percent": 100.0
        }
    
    def _find_connected_locations(self, location_id: str) -> List[str]:
        """Find locations connected to this one."""
        connected = []
        for rel in self._ontology.get("relationships", []):
            if rel["type"] == "leads_to":
                if rel["source"] == location_id:
                    connected.append(rel["target"])
                elif rel.get("bidirectional") and rel["target"] == location_id:
                    connected.append(rel["source"])
        return connected
    
    def _find_characters_at_location(self, location_id: str, characters: List[Dict]) -> List[Dict]:
        """Find characters at a location."""
        char_ids = set()
        for rel in self._ontology.get("relationships", []):
            if rel["type"] == "located_at" and rel["target"] == location_id:
                char_ids.add(rel["source"])
        return [c for c in characters if c["id"] in char_ids]
    
    def _get_relationships_for(self, entity_id: str) -> List[Dict]:
        """Get relationships involving an entity."""
        return [
            r for r in self._ontology.get("relationships", [])
            if r["source"] == entity_id or r["target"] == entity_id
        ]
    
    async def _verify_accuracy(self) -> Optional[AccuracyReport]:
        """
        Verify generated content against source material.
        
        Returns:
            AccuracyReport with verification results
        """
        logger.info("Initializing Accuracy Verifier Agent...")
        self._accuracy_verifier = AccuracyVerifierAgent()
        
        try:
            report = await self._accuracy_verifier.generate_accuracy_report(
                scenes=self._scenes,
                source_chunks=self._chunks,
                entities=self._ontology.get("entities", []),
                relationships=self._ontology.get("relationships", [])
            )
            
            # Store verification results in stats
            self.state.stats["accuracy_score"] = report.overall_score
            self.state.stats["dialogue_accuracy"] = report.dialogue_accuracy
            self.state.stats["scene_accuracy"] = report.scene_accuracy
            self.state.stats["entity_coverage"] = report.entity_coverage
            
            # Add warnings for low accuracy
            if report.overall_score < self.config.accuracy.min_accuracy_score:
                self.state.warnings.append(
                    f"Low accuracy score ({report.overall_score:.1%}). "
                    "Generated content may not be faithful to source material."
                )
            
            for issue in report.critical_issues:
                self.state.warnings.append(f"Accuracy issue: {issue}")
            
            return report
            
        except Exception as e:
            logger.error(f"Accuracy verification failed: {e}")
            self.state.warnings.append(f"Accuracy verification failed: {e}")
            return None
    
    async def _generate_vn_assets(self) -> None:
        """
        Generate Visual Novel assets (images and sounds).
        
        This phase generates:
        - Character sprites with multiple expressions
        - Location backgrounds
        - UI assets
        - Background music
        - Sound effects
        """
        logger.info("")
        logger.info("=" * 60)
        logger.info("VISUAL NOVEL ASSET GENERATION")
        logger.info("=" * 60)
        
        # Initialize agents
        image_agent = None
        sound_agent = None
        coherence_agent = None
        
        asset_stats = {
            "images_generated": 0,
            "audio_generated": 0,
            "errors": [],
        }
        
        try:
            # Initialize coherence agent for style guide
            coherence_agent = AssetCoherenceAgent(config=self.config)
            
            # Extract story metadata
            story_title = self._narrative_structure.get("title", "Unknown Story")
            story_setting = self._narrative_structure.get("setting", "fantasy")
            story_summary = self._narrative_structure.get("summary", "")
            
            # Get characters and locations from ontology
            characters = [
                {
                    "id": ent.get("name", "").lower().replace(" ", "_"),
                    "name": ent.get("name", ""),
                    "description": ent.get("description", ""),
                }
                for ent in self._ontology.get("entities", [])
                if ent.get("type") in ("person", "character", "protagonist", "antagonist", "npc")
            ]
            
            locations = [
                {
                    "id": ent.get("name", "").lower().replace(" ", "_"),
                    "name": ent.get("name", ""),
                    "description": ent.get("description", ""),
                    "mood": "neutral",
                    "environment_type": ent.get("subtype", "interior"),
                }
                for ent in self._ontology.get("entities", [])
                if ent.get("type") in ("location", "place", "room", "area")
            ]
            
            logger.info(f"Found {len(characters)} characters and {len(locations)} locations for asset generation")
            
            # Generate style guide
            logger.info("Analyzing story for visual style...")
            style_result = await coherence_agent.analyze_story_for_style(
                story_title=story_title,
                story_setting=story_setting,
                story_summary=story_summary,
                characters=characters,
                locations=locations,
            )
            
            if style_result.success:
                style_guide = style_result.data
                logger.info(f"Style guide created: {style_guide.art_style} style")
            else:
                logger.warning("Could not create style guide, using defaults")
            
            # Generate images if enabled
            if self.config.image_gen.enabled:
                self._update_state(task="Generating character sprites...")
                image_agent = ImageGeneratorAgent(config=self.config)
                
                if style_guide:
                    image_agent.set_style_guide(
                        art_style=style_guide.art_style,
                        color_palette=style_guide.color_palette,
                        style_prompt=style_guide.style_prompt,
                    )
                
                # Generate all image assets
                logger.info("Generating visual assets...")
                image_result = await image_agent.generate_all_assets(
                    characters=characters[:10],  # Limit for now
                    locations=locations[:10],
                    story_title=story_title,
                    story_setting=story_setting,
                )
                
                if image_result.success:
                    stats = image_result.metadata.get("stats", {})
                    asset_stats["images_generated"] = stats.get("total_images", 0)
                    logger.info(f"Generated {asset_stats['images_generated']} images")
                    
                    # Store character/location asset paths for JSON output
                    self.state.stats["character_assets"] = {
                        cid: assets.model_dump() if hasattr(assets, 'model_dump') else {}
                        for cid, assets in image_result.data.get("characters", {}).items()
                    }
                    self.state.stats["location_assets"] = {
                        lid: assets.model_dump() if hasattr(assets, 'model_dump') else {}
                        for lid, assets in image_result.data.get("locations", {}).items()
                    }
                else:
                    logger.warning(f"Image generation had issues: {image_result.error}")
                    asset_stats["errors"].append(f"Image generation: {image_result.error}")
            
            # Generate sounds if enabled
            if self.config.sound_gen.enabled:
                self._update_state(task="Generating audio assets...")
                sound_agent = SoundGeneratorAgent(config=self.config)
                
                # Generate all audio assets
                logger.info("Generating audio assets...")
                sound_result = await sound_agent.generate_all_sound_assets(
                    locations=locations[:10],
                    story_setting=story_setting,
                )
                
                if sound_result.success:
                    stats = sound_result.metadata.get("stats", {})
                    asset_stats["audio_generated"] = stats.get("total_audio_files", 0)
                    logger.info(f"Generated {asset_stats['audio_generated']} audio files")
                    
                    # Store audio paths
                    self.state.stats["audio_assets"] = sound_result.data
                else:
                    logger.warning(f"Sound generation had issues: {sound_result.error}")
                    asset_stats["errors"].append(f"Sound generation: {sound_result.error}")
            
            # Validate coherence
            if image_agent and self.config.image_gen.enabled:
                logger.info("Validating asset coherence...")
                validation_result = await coherence_agent.validate_asset_coherence(
                    character_assets=image_result.data.get("characters", {}) if image_result.success else {},
                    location_assets=image_result.data.get("locations", {}) if image_result.success else {},
                )
                
                if not validation_result.success:
                    for issue in validation_result.data.get("issues", []):
                        logger.warning(f"Asset coherence issue: {issue}")
            
            # Log summary
            logger.info("")
            logger.info("Asset Generation Summary:")
            logger.info(f"  Images generated: {asset_stats['images_generated']}")
            logger.info(f"  Audio files generated: {asset_stats['audio_generated']}")
            if asset_stats["errors"]:
                logger.warning(f"  Errors: {len(asset_stats['errors'])}")
            
            self.state.stats["asset_generation"] = asset_stats
            
        except Exception as e:
            logger.error(f"Asset generation failed: {e}")
            self.state.warnings.append(f"Asset generation failed: {e}")
            import traceback
            logger.debug(traceback.format_exc())
        
        finally:
            # Cleanup agents
            if image_agent:
                await image_agent.close()
            if sound_agent:
                await sound_agent.close()
            if coherence_agent:
                await coherence_agent.close()
    
    def _validate_story(self) -> Dict[str, Any]:
        """Validate the current story."""
        logger.info("Running story validation...")
        assembler = StoryAssembler()
        result = assembler.assemble(self._scenes)
        
        if result.get("valid"):
            logger.info("Validation passed!")
        else:
            issues = result.get("issues", [])
            logger.warning(f"Validation found {len(issues)} issues")
            for issue in issues[:10]:
                logger.debug(f"  - {issue.get('type', 'ISSUE')}: {issue.get('message', 'Unknown')}")
        
        return result
    
    async def _repair_issues(self) -> None:
        """Repair validation issues."""
        logger.info("Starting issue repair...")
        
        self._fixer = FixerAgent()
        logger.debug("Fixer Agent initialized")
        
        assembler = StoryAssembler()
        result = assembler.assemble(self._scenes)
        
        fixable_issues = [
            i for i in result.get("issues", [])
            if i.get("auto_fixable", True)
        ]
        
        logger.info(f"Found {len(fixable_issues)} fixable issues (max {self.config.validation.max_fix_iterations} repairs)")
        
        fixed_count = 0
        for i, issue in enumerate(fixable_issues[:self.config.validation.max_fix_iterations]):
            issue_msg = issue.get('message', 'Unknown issue')[:50]
            self._update_state(
                progress=0.80 + (0.1 * (i / max(len(fixable_issues), 1))),
                task=f"Fixing issue {i+1}: {issue_msg}..."
            )
            
            logger.debug(f"  Attempting to fix: {issue_msg}")
            
            fix_result = await self._fixer.fix_issue(
                issue=issue,
                affected_scene=self._scenes.get(issue.get("scene_id"), {}),
                surrounding_scenes=[],
                existing_scenes=list(self._scenes.keys()),
                ontology=self._ontology
            )
            
            if fix_result.success and fix_result.data:
                self._scenes = assembler.apply_fixes(self._scenes, [fix_result.data])
                fixed_count += 1
                logger.debug(f"    Fixed successfully")
            else:
                logger.debug(f"    Could not fix: {fix_result.error}")
        
        logger.info(f"Repair complete: {fixed_count}/{len(fixable_issues)} issues fixed")
    
    def save_story(
        self,
        story: Dict[str, Any],
        filename: str = "story.json",
        output_dir: Optional[Path] = None
    ) -> Path:
        """Save compiled story to file."""
        output_path = output_dir or self.config.output_path
        output_path.mkdir(parents=True, exist_ok=True)
        
        file_path = output_path / filename
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(story, f, indent=4, ensure_ascii=False)
        
        logger.info(f"Saved story to {file_path}")
        return file_path
    
    def get_state(self) -> Dict[str, Any]:
        """Get current pipeline state."""
        return {
            "phase": self.state.phase.name,
            "progress": self.state.progress,
            "current_task": self.state.current_task,
            "errors": self.state.errors,
            "warnings": self.state.warnings,
            "stats": self.state.stats
        }
