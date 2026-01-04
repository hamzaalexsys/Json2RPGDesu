"""
Main orchestrator for the Narrative-to-Engine Compiler.

Manages the complete pipeline from PDF input to JSON output.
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
from compiler.agents import (
    EntityExtractorAgent,
    RelationshipMapperAgent,
    NarrativeArchitectAgent,
    RoomBuilderAgent,
    NPCSpawnerAgent,
    CombatDesignerAgent,
    LogicScripterAgent,
    FixerAgent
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

logger = get_logger(__name__)


class PipelinePhase(Enum):
    """Pipeline execution phases."""
    INIT = auto()
    INGESTION = auto()
    ONTOLOGY = auto()
    NARRATIVE = auto()
    CONSTRUCTION = auto()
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


class Orchestrator:
    """
    Main orchestrator for the compilation pipeline.
    
    Manages the complete flow:
    1. PDF/Text ingestion and chunking
    2. Entity and relationship extraction
    3. Narrative structure generation
    4. Scene construction
    5. Validation and repair
    6. Final assembly
    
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
        
        # Agents
        self._entity_extractor: Optional[EntityExtractorAgent] = None
        self._relationship_mapper: Optional[RelationshipMapperAgent] = None
        self._narrative_architect: Optional[NarrativeArchitectAgent] = None
        self._room_builder: Optional[RoomBuilderAgent] = None
        self._npc_spawner: Optional[NPCSpawnerAgent] = None
        self._combat_designer: Optional[CombatDesignerAgent] = None
        self._logic_scripter: Optional[LogicScripterAgent] = None
        self._fixer: Optional[FixerAgent] = None
        
        # Validation
        self._issue_tracker = IssueTracker()
        
        # Data
        self._chunks: List[Dict[str, Any]] = []
        self._ontology: Dict[str, Any] = {}
        self._narrative_structure: Dict[str, Any] = {}
        self._scenes: Dict[str, Any] = {}
    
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
    
    async def compile_pdf(self, pdf_path: str | Path) -> Dict[str, Any]:
        """
        Compile a PDF into a playable story.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Compilation result with 'success', 'story', 'stats'
        """
        self.state = PipelineState(started_at=datetime.now())
        
        try:
            # Phase 1: Ingestion
            self._update_state(PipelinePhase.INGESTION, 0.0, "Parsing PDF...")
            
            parser = PDFParser()
            doc = parser.parse(pdf_path)
            
            if not doc:
                raise ValueError(f"Failed to parse PDF: {pdf_path}")
            
            return await self._compile_text(doc.full_text)
            
        except Exception as e:
            self.state.phase = PipelinePhase.ERROR
            self.state.errors.append(str(e))
            logger.error(f"Compilation failed: {e}")
            raise
    
    async def compile_text(self, text: str) -> Dict[str, Any]:
        """
        Compile text into a playable story.
        
        Args:
            text: Source text content
            
        Returns:
            Compilation result
        """
        self.state = PipelineState(started_at=datetime.now())
        
        try:
            return await self._compile_text(text)
        except Exception as e:
            self.state.phase = PipelinePhase.ERROR
            self.state.errors.append(str(e))
            logger.error(f"Compilation failed: {e}")
            raise
    
    async def _compile_text(self, text: str) -> Dict[str, Any]:
        """Internal compilation logic."""
        
        logger.info(f"Starting compilation of {len(text)} characters of text")
        logger.debug(f"First 200 chars: {text[:200]}...")
        
        # Phase 1: Chunking
        self._update_state(PipelinePhase.INGESTION, 0.1, "Chunking text...")
        
        chunker = SemanticChunker(
            max_chunk_size=self.config.chunking.max_chunk_size,
            overlap=self.config.chunking.chunk_overlap
        )
        logger.debug(f"Chunker config: max_size={self.config.chunking.max_chunk_size}, overlap={self.config.chunking.chunk_overlap}")
        
        chunks = chunker.chunk(text)
        logger.info(f"Created {len(chunks)} text chunks")
        
        self._chunks = [{"id": c.id, "content": c.content, "metadata": {"index": i}} for i, c in enumerate(chunks)]
        self.state.stats["chunk_count"] = len(self._chunks)
        
        for i, chunk in enumerate(self._chunks[:3]):  # Log first 3 chunks
            logger.debug(f"  Chunk {i}: {len(chunk['content'])} chars - '{chunk['content'][:50]}...'")
        
        # Add to vector store
        self._update_state(progress=0.15, task="Indexing chunks in vector store...")
        added = self.vector_store.add_chunks(self._chunks)
        logger.info(f"Indexed {added} chunks in vector store")
        
        # Phase 2: Ontology Extraction
        self._update_state(PipelinePhase.ONTOLOGY, 0.2, "Extracting entities...")
        
        await self._extract_ontology(text)
        
        # Phase 3: Narrative Structure
        self._update_state(PipelinePhase.NARRATIVE, 0.35, "Building narrative structure...")
        
        await self._build_narrative_structure(text)
        
        # Phase 4: Scene Construction
        self._update_state(PipelinePhase.CONSTRUCTION, 0.45, "Constructing scenes...")
        
        await self._construct_scenes()
        
        # Phase 5: Validation
        self._update_state(PipelinePhase.VALIDATION, 0.75, "Validating story graph...")
        
        validation_result = self._validate_story()
        
        # Phase 6: Repair (if needed)
        if not validation_result["valid"]:
            self._update_state(PipelinePhase.REPAIR, 0.80, "Repairing issues...")
            await self._repair_issues()
            
            # Re-validate
            validation_result = self._validate_story()
        
        # Phase 7: Assembly
        self._update_state(PipelinePhase.ASSEMBLY, 0.90, "Assembling final story...")
        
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
        logger.info(f"Success: {assembly_result['valid']}")
        
        if assembly_result.get("issues"):
            logger.warning(f"Remaining issues: {len(assembly_result['issues'])}")
        
        return {
            "success": assembly_result["valid"],
            "story": optimized_story,
            "stats": {
                **self.state.stats,
                **assembly_result["stats"],
                "duration_seconds": duration
            },
            "issues": assembly_result["issues"],
            "warnings": self.state.warnings
        }
    
    async def _extract_ontology(self, text: str) -> None:
        """Extract entities and relationships."""
        logger.info("Starting ontology extraction...")
        
        # Create ontology
        ontology = self.ontology_store.create_ontology(text[:10000])
        logger.debug(f"Created ontology record with ID: {ontology.id}")
        
        # Extract entities
        logger.info("Initializing Entity Extractor Agent...")
        self._entity_extractor = EntityExtractorAgent()
        
        chunks_to_process = self._chunks[:50]
        logger.info(f"Extracting entities from {len(chunks_to_process)} chunks...")
        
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
        context_chunks = [c["content"] for c in self._chunks[:20]]
        logger.info(f"Mapping relationships for {len(entities_for_rel)} entities using {len(context_chunks)} context chunks...")
        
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
    
    async def _build_narrative_structure(self, text: str) -> None:
        """Build the narrative/quest structure."""
        logger.info("Building narrative structure...")
        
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
        
        logger.info(f"Creating narrative structure from {len(text[:8000])} char summary...")
        
        result = await self._narrative_architect.create_structure(
            summary=text[:8000],
            entities_by_type=entities_by_type,
            relationships=self._ontology.get("relationships", [])
        )
        
        if result.success:
            self._narrative_structure = result.data
            chapters = result.data.get("chapters", [])
            self.state.stats["chapter_count"] = len(chapters)
            
            logger.info(f"Created narrative with {len(chapters)} chapters")
            for i, chapter in enumerate(chapters):
                logger.debug(f"  Chapter {i+1}: {chapter.get('title', 'Untitled')}")
        else:
            logger.warning(f"Narrative structure creation failed: {result.error}")
            self._narrative_structure = {"chapters": []}
    
    async def _construct_scenes(self) -> None:
        """Construct all scenes."""
        logger.info("Starting scene construction...")
        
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
        
        # Get locations from ontology
        locations = [e for e in self._ontology.get("entities", []) if e.get("type") == "location"]
        characters = [e for e in self._ontology.get("entities", []) if e.get("type") == "character"]
        enemies = [e for e in self._ontology.get("entities", []) if e.get("type") == "enemy"]
        
        logger.info(f"Found {len(locations)} locations, {len(characters)} characters, {len(enemies)} enemies")
        
        # Build scenes for each location
        total_locations = len(locations) if locations else 1
        
        if not locations:
            logger.warning("No locations found in ontology, creating default starting area")
            locations = [{"id": "start_area", "name": "Starting Area", "type": "location"}]
        
        for i, location in enumerate(locations):
            loc_name = location.get('name', location['id'])
            progress = 0.45 + (0.25 * (i / total_locations))
            self._update_state(progress=progress, task=f"Building location: {loc_name}")
            
            logger.info(f"")
            logger.info(f"--- Location {i+1}/{len(locations)}: {loc_name} ---")
            
            # Get context from vector store
            logger.debug(f"  Searching vector store for context about '{loc_name}'...")
            context_results = self.vector_store.search_by_location(
                location["id"],
                location.get("name", ""),
                top_k=5
            )
            context = "\n".join([r["content"] for r in context_results])
            logger.debug(f"  Found {len(context_results)} relevant text chunks ({len(context)} chars)")
            
            # Find connected locations
            connected = self._find_connected_locations(location["id"])
            logger.debug(f"  Connected locations: {connected or 'none'}")
            
            # Find characters at this location
            chars_here = self._find_characters_at_location(location["id"], characters)
            logger.debug(f"  Characters present: {[c.get('name', c['id']) for c in chars_here] or 'none'}")
            
            # Build room
            logger.info(f"  Calling Room Builder for {loc_name}...")
            room_result = await self._room_builder.build_for_location(
                location_id=location["id"],
                location_data=location,
                text_context=context,
                connected_locations=connected,
                characters=[c["id"] for c in chars_here],
                items=[],
                chapter=""
            )
            
            if room_result.success:
                scenes_created = room_result.data.get("scenes", [])
                logger.info(f"  Room Builder created {len(scenes_created)} scenes")
                first_location_scene = None
                for scene in scenes_created:
                    scene_id = scene["id"]
                    self._scenes[scene_id] = {
                        "title": scene.get("title"),
                        "description": scene["description"],
                        "choices": scene["choices"]
                    }
                    logger.debug(f"    + Scene: {scene_id}")
                    # Track the first scene for this location (to use as return scene for NPCs)
                    if first_location_scene is None:
                        first_location_scene = scene_id
            else:
                logger.warning(f"  Room Builder failed for {loc_name}: {room_result.error}")
            
            # Determine the return scene for NPCs at this location
            location_return_scene = first_location_scene or f"{location['id']}_entrance"
            if location_return_scene not in self._scenes:
                # Fallback: find any scene starting with this location
                for scene_id in self._scenes.keys():
                    if scene_id.startswith(location['id']) and scene_id not in ["config", "start", "end"]:
                        location_return_scene = scene_id
                        break
            logger.debug(f"  NPC return scene for {loc_name}: {location_return_scene}")
            
            # Build NPC dialogues
            for char in chars_here[:2]:  # Limit NPCs per location
                char_name = char.get('name', char['id'])
                logger.info(f"  Spawning NPC: {char_name}...")
                
                npc_result = await self._npc_spawner.spawn_npc(
                    character_id=char["id"],
                    character_data=char,
                    location_scene_id=location_return_scene,
                    relationships=self._get_relationships_for(char["id"]),
                    text_context=context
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
                else:
                    logger.warning(f"    NPC Spawner failed for {char_name}: {npc_result.error}")
        
        # Build combat encounters
        logger.info(f"")
        logger.info(f"--- Building {min(len(enemies), 5)} combat encounters ---")
        
        for enemy in enemies[:5]:  # Limit enemies
            enemy_name = enemy.get('name', enemy['id'])
            logger.info(f"  Designing combat for: {enemy_name}...")
            
            combat_result = await self._combat_designer.design_combat(
                enemy_id=enemy["id"],
                enemy_data=enemy,
                trigger_scene_id="start",  # Will be properly linked
                difficulty="medium"
            )
            
            if combat_result.success:
                victory_scenes = combat_result.data.get("victory_scenes", [])
                defeat_scenes = combat_result.data.get("defeat_scenes", [])
                logger.info(f"    Created {len(victory_scenes)} victory + {len(defeat_scenes)} defeat scenes")
                
                # Fix dangling next_scene references in combat result scenes
                all_combat_scenes = victory_scenes + defeat_scenes
                for scene in all_combat_scenes:
                    self._fix_scene_references(scene)
                
                for scene in victory_scenes:
                    self._scenes[scene["id"]] = scene
                for scene in defeat_scenes:
                    self._scenes[scene["id"]] = scene
            else:
                logger.warning(f"    Combat design failed for {enemy_name}: {combat_result.error}")
        
        # Ensure start scene exists
        if "start" not in self._scenes:
            first_location = locations[0]["id"] if locations else "main"
            
            # Find the first scene for the first location
            # Try common patterns: {location}_entrance, {location}_main, {location}, or any scene starting with location
            next_scene = "end"  # Default fallback
            
            # Priority order for finding the first scene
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
            
            # If still not found, look for any scene starting with the location name
            if next_scene == "end":
                for scene_id in self._scenes.keys():
                    if scene_id.startswith(first_location) and scene_id not in ["config", "start", "end"]:
                        next_scene = scene_id
                        break
            
            # If still nothing, just grab the first non-system scene
            if next_scene == "end":
                for scene_id in self._scenes.keys():
                    if scene_id not in ["config", "start", "end"]:
                        next_scene = scene_id
                        break
            
            logger.info(f"Creating start scene (links to: {next_scene})")
            logger.debug(f"  Available scenes: {[s for s in self._scenes.keys() if s not in ['config']][:10]}...")
            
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
        
        # Fix all dangling references across all scenes
        self._fix_all_dangling_references()
        
        total_scenes = len(self._scenes) - 1  # Exclude config
        self.state.stats["scene_count"] = total_scenes
        logger.info(f"")
        logger.info(f"Scene construction complete: {total_scenes} scenes created")
    
    def _fix_scene_references(self, scene: Dict[str, Any]) -> None:
        """Fix dangling next_scene references in a scene to point to existing scenes."""
        valid_scene_ids = set(self._scenes.keys()) | {"start", "end"}
        
        for choice in scene.get("choices", []):
            next_scene = choice.get("next_scene", "")
            if next_scene and next_scene not in valid_scene_ids:
                # Use "end" as the safest fallback
                choice["next_scene"] = "end"
    
    def _fix_all_dangling_references(self) -> None:
        """Fix all dangling scene references across the entire story."""
        valid_scene_ids = set(self._scenes.keys()) | {"start", "end"}
        fixed_count = 0
        
        logger.info("Fixing dangling scene references...")
        
        for scene_id, scene in self._scenes.items():
            if scene_id == "config":
                continue
                
            for choice in scene.get("choices", []):
                next_scene = choice.get("next_scene", "")
                
                # Skip if already valid
                if next_scene in valid_scene_ids:
                    continue
                
                if not next_scene:
                    continue
                    
                # Try to find a close match
                new_target = None
                
                # Try exact prefix match (e.g., "village_main" -> "village_entrance")
                prefix = next_scene.rsplit("_", 1)[0] if "_" in next_scene else next_scene
                for sid in valid_scene_ids:
                    if sid.startswith(prefix) and sid not in ["config", "start"]:
                        new_target = sid
                        break
                
                # If no match found, use "end" as fallback
                if not new_target:
                    new_target = "end"
                
                logger.debug(f"  Fixed: {scene_id} -> {next_scene} => {new_target}")
                choice["next_scene"] = new_target
                fixed_count += 1
        
        if fixed_count > 0:
            logger.info(f"  Fixed {fixed_count} dangling references")
    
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
            for issue in issues[:10]:  # Show first 10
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

