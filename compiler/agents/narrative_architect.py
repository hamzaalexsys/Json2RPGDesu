"""
Narrative Architect Agent - Phase 3

Creates the quest spine - high-level story structure with chapters,
main quest progression, and chunk assignments for full book coverage.

Enhanced with:
- Chunked generation for large books (>50 chunks)
- Two-phase approach: outline first, then detailed chapters
- Avoids truncation by generating chapters in batches
"""

import traceback
from typing import Optional, Dict, Any, List

from compiler.config import get_config
from compiler.llm.client import LLMResponse
from compiler.llm.response_parser import extract_json
from compiler.quest.spine import QuestSpine, Chapter, QuestStep, QuestObjective
from .base import BaseAgent, AgentResult

# Import logging with fallback
try:
    from compiler.logging_config import get_logger
    logger = get_logger(__name__)
except ImportError:
    import logging
    logger = logging.getLogger(__name__)


class NarrativeArchitectAgent(BaseAgent):
    """
    Agent for creating the narrative structure (quest spine).
    
    Enhanced to:
    - Process FULL book content (not truncated)
    - Create detailed quest spine with chunk assignments
    - Handle large texts via batching/summarization
    - Track enemies per chapter for combat integration
    
    Outputs:
    - Chapter/act breakdown
    - Main quest line with objectives
    - Side quests
    - Location sequence
    - Character/enemy assignments per chapter
    - Chunk-to-chapter mapping
    
    Example:
        agent = NarrativeArchitectAgent()
        result = await agent.create_structure(
            full_text="Complete book text...",
            chunks=[...],
            entities_by_type={...},
            relationships=[...]
        )
        
        if result.success:
            quest_spine = result.data["quest_spine"]
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._max_prompt_chars = 30000  # Maximum chars for LLM prompt
    
    @property
    def agent_name(self) -> str:
        return "narrative_architect"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the narrative structure prompt."""
        summary = context.get("summary", "")
        full_text = context.get("full_text", "")
        chunk_count = context.get("chunk_count", 0)
        entities = context.get("entities", {})
        relationships = context.get("relationships", [])
        
        # Use full text if provided and not too long, otherwise use summary
        story_content = full_text if full_text and len(full_text) < self._max_prompt_chars else summary
        
        prompt = f"STORY CONTENT ({len(story_content)} characters):\n{story_content}\n\n"
        
        if chunk_count:
            prompt += f"NOTE: Story has {chunk_count} text chunks total. Ensure all content is covered.\n\n"
        
        # Format key entities with types
        if entities:
            prompt += "KEY ENTITIES:\n"
            for entity_type, entity_list in entities.items():
                if entity_list:
                    # Include all entities, not just 10
                    names = [f"{e['name']} ({e['id']})" for e in entity_list]
                    prompt += f"- {entity_type.title()} ({len(entity_list)} total): {', '.join(names)}\n"
            prompt += "\n"
        
        # Add ALL relationships (important for quest flow)
        if relationships:
            prompt += "KEY RELATIONSHIPS:\n"
            for rel in relationships:  # No limit
                prompt += f"- {rel['source']} {rel['type'].replace('_', ' ')} {rel['target']}\n"
            prompt += "\n"
        
        prompt += """TASK: Create a comprehensive narrative structure for a game adaptation.

REQUIREMENTS:
1. Chapter breakdown with ALL locations, characters, enemies, and objectives
2. Main quest progression covering the ENTIRE story
3. Each chapter must include:
   - All locations relevant to that chapter
   - All characters that appear
   - All enemies that are encountered
   - Clear objectives from the source material
4. Assign every entity to at least one chapter
5. Side quests for optional content

IMPORTANT: Ensure FULL COVERAGE of the source material. Every location, character, and enemy must appear in at least one chapter.

Output valid JSON with 'title', 'chapters', 'main_quest_line', and 'side_quests'."""
        
        return prompt
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process and validate narrative structure."""
        data = extract_json(response.content)
        
        if not data:
            raise ValueError("Failed to extract JSON from response")
        
        # Validate structure
        if "chapters" not in data:
            raise ValueError("Response missing 'chapters' key")
        
        # Get entities from context for validation
        entities = context.get("entities", {})
        all_locations = set(e["id"] for e in entities.get("location", []))
        all_characters = set(e["id"] for e in entities.get("character", []))
        all_enemies = set(e["id"] for e in entities.get("enemy", []))
        
        # Normalize chapters with enhanced fields
        normalized_chapters = []
        covered_locations = set()
        covered_characters = set()
        covered_enemies = set()
        
        for i, chapter in enumerate(data.get("chapters", [])):
            normalized = self._normalize_chapter(chapter, i + 1, entities)
            normalized_chapters.append(normalized)
            
            # Track coverage
            covered_locations.update(normalized.get("locations", []))
            covered_characters.update(normalized.get("characters", []))
            covered_enemies.update(normalized.get("enemies", []))
        
        # Log coverage
        logger.info(f"Location coverage: {len(covered_locations)}/{len(all_locations)}")
        logger.info(f"Character coverage: {len(covered_characters)}/{len(all_characters)}")
        logger.info(f"Enemy coverage: {len(covered_enemies)}/{len(all_enemies)}")
        
        # Ensure all entities are covered - add to last chapter if missing
        if normalized_chapters:
            last_chapter = normalized_chapters[-1]
            
            missing_locations = all_locations - covered_locations
            if missing_locations:
                logger.warning(f"Adding {len(missing_locations)} uncovered locations to last chapter")
                last_chapter["locations"].extend(list(missing_locations))
            
            missing_characters = all_characters - covered_characters
            if missing_characters:
                logger.warning(f"Adding {len(missing_characters)} uncovered characters to last chapter")
                last_chapter["characters"].extend(list(missing_characters))
            
            missing_enemies = all_enemies - covered_enemies
            if missing_enemies:
                logger.warning(f"Adding {len(missing_enemies)} uncovered enemies to last chapter")
                last_chapter["enemies"].extend(list(missing_enemies))
        
        data["chapters"] = normalized_chapters
        
        # Ensure main quest line exists
        if "main_quest_line" not in data:
            data["main_quest_line"] = self._generate_quest_line(normalized_chapters)
        
        # Ensure side quests is at least an empty list
        if "side_quests" not in data:
            data["side_quests"] = []
        
        logger.info(f"Created narrative with {len(normalized_chapters)} chapters")
        return data
    
    def _normalize_chapter(
        self, 
        chapter: Dict[str, Any], 
        default_order: int,
        entities: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """Normalize chapter data with enhanced fields."""
        chapter_id = chapter.get("id", f"chapter_{default_order}")
        
        # Get location IDs, matching by name if needed
        locations = chapter.get("locations", [])
        normalized_locations = self._normalize_entity_ids(locations, entities.get("location", []))
        
        # Get character IDs
        characters = chapter.get("characters", [])
        normalized_characters = self._normalize_entity_ids(characters, entities.get("character", []))
        
        # Get enemy IDs (NEW - important for combat integration)
        enemies = chapter.get("enemies", [])
        normalized_enemies = self._normalize_entity_ids(enemies, entities.get("enemy", []))
        
        # Get item IDs
        key_items = chapter.get("key_items", [])
        normalized_items = self._normalize_entity_ids(key_items, entities.get("item", []))
        
        return {
            "id": chapter_id,
            "title": chapter.get("title", f"Chapter {default_order}"),
            "description": chapter.get("description", ""),
            "locations": normalized_locations,
            "characters": normalized_characters,
            "enemies": normalized_enemies,  # NEW field
            "key_items": normalized_items,
            "objectives": chapter.get("objectives", []),
            "sequence_order": chapter.get("sequence_order", default_order),
            "is_optional": chapter.get("is_optional", False),
            "unlock_condition": chapter.get("unlock_condition"),
            "estimated_scenes": chapter.get("estimated_scenes", 5)
        }
    
    def _normalize_entity_ids(
        self,
        ids_or_names: List[str],
        entities: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Normalize a list of entity IDs or names to proper IDs.
        
        The LLM might return names or IDs, so we try to match both.
        """
        if not ids_or_names:
            return []
        
        # Build lookup maps
        id_set = {e["id"] for e in entities}
        name_to_id = {e["name"].lower(): e["id"] for e in entities}
        alias_to_id = {}
        for e in entities:
            for alias in e.get("aliases", []):
                alias_to_id[alias.lower()] = e["id"]
        
        normalized = []
        for value in ids_or_names:
            if not value:
                continue
            
            # Check if it's already a valid ID
            if value in id_set:
                normalized.append(value)
            # Check if it's a name
            elif value.lower() in name_to_id:
                normalized.append(name_to_id[value.lower()])
            # Check aliases
            elif value.lower() in alias_to_id:
                normalized.append(alias_to_id[value.lower()])
            # Try snake_case conversion
            else:
                snake_id = value.lower().replace(" ", "_").replace("-", "_")
                if snake_id in id_set:
                    normalized.append(snake_id)
                else:
                    # Keep as-is, might be valid
                    normalized.append(value)
        
        return list(set(normalized))  # Remove duplicates
    
    def _generate_quest_line(self, chapters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate main quest line from chapters."""
        quest_line = []
        
        for i, chapter in enumerate(chapters):
            step = {
                "step": i + 1,
                "chapter_id": chapter["id"],
                "objective": chapter["objectives"][0] if chapter["objectives"] else chapter["title"],
                "success_leads_to": chapters[i + 1]["id"] if i < len(chapters) - 1 else "end",
                "failure_leads_to": f"retry_{chapter['id']}",
                "locations": chapter.get("locations", []),
                "enemies": chapter.get("enemies", [])  # Include enemies for combat
            }
            quest_line.append(step)
        
        return quest_line
    
    async def _summarize_large_text(
        self,
        text: str,
        max_output_chars: int = 8000
    ) -> str:
        """
        Summarize large text for processing.
        
        For very large books, we need to summarize before narrative extraction.
        """
        if len(text) <= max_output_chars:
            return text
        
        # Simple chunking and truncation
        # In production, you might use an LLM call for summarization
        chunk_size = max_output_chars // 3
        beginning = text[:chunk_size]
        middle_start = len(text) // 2 - chunk_size // 2
        middle = text[middle_start:middle_start + chunk_size]
        ending = text[-chunk_size:]
        
        return f"{beginning}\n\n[... middle section ...]\n\n{middle}\n\n[... later section ...]\n\n{ending}"
    
    async def create_structure(
        self,
        full_text: str,
        chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> AgentResult:
        """
        Create the full narrative structure with quest spine.
        
        Enhanced to:
        - Accept full text (not truncated)
        - Process all chunks
        - Create quest spine with chunk assignments
        - Use CHUNKED GENERATION for large books to avoid truncation
        
        Args:
            full_text: Complete story text
            chunks: All text chunks
            entities_by_type: Entities grouped by type
            relationships: Entity relationships
            
        Returns:
            AgentResult with narrative structure and quest spine
        """
        config = get_config()
        
        # Check if this is a large book that needs chunked generation
        is_large_book = len(chunks) > config.large_book_chunk_threshold
        
        if is_large_book:
            logger.info(f"Large book detected ({len(chunks)} chunks > {config.large_book_chunk_threshold}). "
                       f"Using chunked generation to avoid truncation.")
            return await self._create_structure_chunked(
                full_text, chunks, entities_by_type, relationships
            )
        
        # Standard single-call generation for smaller books
        return await self._create_structure_single(
            full_text, chunks, entities_by_type, relationships
        )
    
    async def _create_structure_single(
        self,
        full_text: str,
        chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> AgentResult:
        """Single-call structure generation for smaller books."""
        # Prepare text - summarize if too large for prompt
        if len(full_text) > self._max_prompt_chars:
            logger.info(f"Text too large ({len(full_text)} chars), summarizing...")
            processed_text = await self._summarize_large_text(full_text, self._max_prompt_chars)
        else:
            processed_text = full_text
        
        # Execute the LLM call
        result = await self.execute({
            "full_text": processed_text,
            "summary": processed_text[:8000],
            "chunk_count": len(chunks),
            "entities": entities_by_type,
            "relationships": relationships
        })
        
        if not result.success:
            return result
        
        # Build quest spine from result
        narrative_data = result.data
        all_entities = []
        for entity_list in entities_by_type.values():
            all_entities.extend(entity_list)
        
        quest_spine = QuestSpine.from_narrative_result(
            narrative_data=narrative_data,
            entities=all_entities,
            chunks=chunks
        )
        
        # Assign chunks to chapters based on entity mentions
        self._assign_chunks_to_chapters(quest_spine, chunks, entities_by_type)
        
        # Add quest spine to result
        result.data["quest_spine"] = quest_spine
        
        return result
    
    async def _create_structure_chunked(
        self,
        full_text: str,
        chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> AgentResult:
        """
        Chunked structure generation for large books.
        
        Phase 1: Generate chapter outline (lightweight - just titles and themes)
        Phase 2: Generate detailed structure for each chapter batch
        Phase 3: Merge all chapters
        
        This avoids truncation by splitting large outputs into smaller calls.
        """
        logger.info("Starting chunked narrative generation...")
        
        # Phase 1: Generate chapter outline
        logger.info("Phase 1: Generating chapter outline...")
        outline_result = await self._generate_chapter_outline(
            full_text, entities_by_type, relationships
        )
        
        if not outline_result.get("chapters"):
            logger.error("Failed to generate chapter outline")
            return AgentResult(
                success=False,
                error="Failed to generate chapter outline for large book"
            )
        
        outline_chapters = outline_result["chapters"]
        logger.info(f"Outline generated: {len(outline_chapters)} chapters")
        
        # Phase 2: Generate detailed chapter structures in batches
        logger.info("Phase 2: Generating detailed chapter structures...")
        detailed_chapters = []
        
        # Process chapters in batches of 3-4 to avoid truncation
        batch_size = 3
        for i in range(0, len(outline_chapters), batch_size):
            batch = outline_chapters[i:i + batch_size]
            logger.info(f"  Processing chapters {i+1}-{i+len(batch)} of {len(outline_chapters)}")
            
            # Get relevant chunks for this batch of chapters
            batch_chunks = self._get_chunks_for_chapters(batch, chunks, entities_by_type)
            
            batch_result = await self._generate_chapter_details(
                batch, batch_chunks, entities_by_type, relationships
            )
            
            if batch_result:
                detailed_chapters.extend(batch_result)
            else:
                # If batch fails, use outline data as fallback
                logger.warning(f"Failed to get details for chapters {i+1}-{i+len(batch)}, using outline")
                detailed_chapters.extend(batch)
        
        # Phase 3: Merge into final structure
        logger.info("Phase 3: Merging chapter data...")
        final_data = self._merge_chapter_results(
            outline_result, detailed_chapters, entities_by_type
        )
        
        # Build quest spine from merged result
        all_entities = []
        for entity_list in entities_by_type.values():
            all_entities.extend(entity_list)
        
        quest_spine = QuestSpine.from_narrative_result(
            narrative_data=final_data,
            entities=all_entities,
            chunks=chunks
        )
        
        # Assign chunks to chapters
        self._assign_chunks_to_chapters(quest_spine, chunks, entities_by_type)
        
        final_data["quest_spine"] = quest_spine
        
        logger.info(f"Chunked generation complete: {len(final_data['chapters'])} chapters")
        
        return AgentResult(success=True, data=final_data)
    
    async def _generate_chapter_outline(
        self,
        full_text: str,
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate a lightweight chapter outline (titles, themes, key entities)."""
        # Use a shorter summary for outline
        summary = await self._summarize_large_text(full_text, 15000)
        
        outline_prompt = f"""STORY SUMMARY ({len(summary)} characters):
{summary}

ENTITIES AVAILABLE:
- Locations ({len(entities_by_type.get('location', []))}): {', '.join(e['name'] for e in entities_by_type.get('location', [])[:20])}
- Characters ({len(entities_by_type.get('character', []))}): {', '.join(e['name'] for e in entities_by_type.get('character', [])[:20])}
- Enemies ({len(entities_by_type.get('enemy', []))}): {', '.join(e['name'] for e in entities_by_type.get('enemy', [])[:15])}

TASK: Create a CHAPTER OUTLINE for this story. For each chapter, provide:
1. Chapter ID and title
2. Brief description (1-2 sentences)
3. Key theme/event
4. Main location names (just names, not full details)
5. Main character names appearing
6. Main enemy names appearing

IMPORTANT: Keep this lightweight! Don't include full entity details yet - just names.
Aim for natural story divisions (5-15 chapters typically).

Output JSON with 'title' (story title) and 'chapters' array:
{{
    "title": "Story Title",
    "chapters": [
        {{
            "id": "chapter_1",
            "title": "Chapter Title",
            "description": "Brief description",
            "theme": "main theme/event",
            "location_names": ["Location 1", "Location 2"],
            "character_names": ["Character 1"],
            "enemy_names": ["Enemy 1"]
        }}
    ]
}}"""
        
        try:
            response = await self.client.generate(
                system_prompt=self._build_system_prompt({}),
                user_prompt=outline_prompt,
                max_tokens=8192  # Smaller output for outline
            )
            
            data = extract_json(response.content)
            if data and "chapters" in data:
                return data
        except Exception as e:
            logger.error(f"Failed to generate chapter outline: {e}")
        
        return {"title": "Unknown", "chapters": []}
    
    async def _generate_chapter_details(
        self,
        chapter_outlines: List[Dict[str, Any]],
        relevant_chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate detailed structure for a batch of chapters."""
        # Format chapter outlines
        outline_text = ""
        for ch in chapter_outlines:
            outline_text += f"- {ch.get('id', 'unknown')}: {ch.get('title', 'Untitled')}\n"
            outline_text += f"  Theme: {ch.get('theme', 'N/A')}\n"
            outline_text += f"  Locations: {', '.join(ch.get('location_names', []))}\n"
            outline_text += f"  Characters: {', '.join(ch.get('character_names', []))}\n"
            outline_text += f"  Enemies: {', '.join(ch.get('enemy_names', []))}\n\n"
        
        # Format relevant chunk content
        chunk_content = "\n---\n".join(c.get("content", "")[:1000] for c in relevant_chunks[:10])
        
        # Format entities (only those mentioned in outlines)
        mentioned_locations = set()
        mentioned_characters = set()
        mentioned_enemies = set()
        
        for ch in chapter_outlines:
            for name in ch.get("location_names", []):
                mentioned_locations.add(name.lower())
            for name in ch.get("character_names", []):
                mentioned_characters.add(name.lower())
            for name in ch.get("enemy_names", []):
                mentioned_enemies.add(name.lower())
        
        relevant_entities = "RELEVANT ENTITIES:\n"
        
        for loc in entities_by_type.get("location", []):
            if loc["name"].lower() in mentioned_locations:
                relevant_entities += f"- Location: {loc['name']} ({loc['id']})\n"
        
        for char in entities_by_type.get("character", []):
            if char["name"].lower() in mentioned_characters:
                relevant_entities += f"- Character: {char['name']} ({char['id']})\n"
        
        for enemy in entities_by_type.get("enemy", []):
            if enemy["name"].lower() in mentioned_enemies:
                relevant_entities += f"- Enemy: {enemy['name']} ({enemy['id']})\n"
        
        detail_prompt = f"""CHAPTER OUTLINES TO EXPAND:
{outline_text}

{relevant_entities}

RELEVANT STORY EXCERPTS:
{chunk_content[:5000]}

TASK: Provide DETAILED structure for these {len(chapter_outlines)} chapters.
For each chapter, include:
1. Full location IDs (use the entity IDs like 'location_name')
2. Full character IDs
3. Full enemy IDs  
4. Specific objectives (2-4 per chapter)
5. Key items if any
6. sequence_order number

Output JSON array of detailed chapters:
{{
    "chapters": [
        {{
            "id": "chapter_id",
            "title": "Chapter Title",
            "description": "Full description",
            "locations": ["location_id_1", "location_id_2"],
            "characters": ["character_id_1"],
            "enemies": ["enemy_id_1"],
            "objectives": ["Objective 1", "Objective 2"],
            "key_items": [],
            "sequence_order": 1
        }}
    ]
}}"""
        
        try:
            response = await self.client.generate(
                system_prompt=self._build_system_prompt({}),
                user_prompt=detail_prompt,
                max_tokens=16384  # Reasonable size for batch of 3-4 chapters
            )
            
            data = extract_json(response.content)
            if data and "chapters" in data:
                return data["chapters"]
        except Exception as e:
            logger.error(f"Failed to generate chapter details: {e}")
        
        return []
    
    def _get_chunks_for_chapters(
        self,
        chapters: List[Dict[str, Any]],
        all_chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]]
    ) -> List[Dict[str, Any]]:
        """Get chunks relevant to a set of chapters based on entity mentions."""
        # Build search terms from chapter outlines
        search_terms = set()
        for ch in chapters:
            for name in ch.get("location_names", []):
                search_terms.add(name.lower())
            for name in ch.get("character_names", []):
                search_terms.add(name.lower())
            for name in ch.get("enemy_names", []):
                search_terms.add(name.lower())
        
        # Find chunks mentioning these terms
        relevant = []
        for chunk in all_chunks:
            content = chunk.get("content", "").lower()
            for term in search_terms:
                if term in content:
                    relevant.append(chunk)
                    break
        
        # Return at most 20 chunks per batch
        return relevant[:20]
    
    def _merge_chapter_results(
        self,
        outline_result: Dict[str, Any],
        detailed_chapters: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        """Merge outline and detailed chapters into final structure."""
        # Build lookup for detailed chapters
        detail_lookup = {ch.get("id", ""): ch for ch in detailed_chapters}
        
        # Merge - prefer detailed data when available
        merged_chapters = []
        for outline_ch in outline_result.get("chapters", []):
            ch_id = outline_ch.get("id", "")
            
            if ch_id in detail_lookup:
                # Use detailed version but fill in any missing fields from outline
                detailed = detail_lookup[ch_id]
                merged = {
                    "id": ch_id,
                    "title": detailed.get("title") or outline_ch.get("title", "Unknown"),
                    "description": detailed.get("description") or outline_ch.get("description", ""),
                    "locations": detailed.get("locations", []),
                    "characters": detailed.get("characters", []),
                    "enemies": detailed.get("enemies", []),
                    "objectives": detailed.get("objectives", []),
                    "key_items": detailed.get("key_items", []),
                    "sequence_order": detailed.get("sequence_order", len(merged_chapters) + 1)
                }
            else:
                # Use outline and try to map names to IDs
                merged = {
                    "id": ch_id,
                    "title": outline_ch.get("title", "Unknown"),
                    "description": outline_ch.get("description", ""),
                    "locations": self._names_to_ids(
                        outline_ch.get("location_names", []),
                        entities_by_type.get("location", [])
                    ),
                    "characters": self._names_to_ids(
                        outline_ch.get("character_names", []),
                        entities_by_type.get("character", [])
                    ),
                    "enemies": self._names_to_ids(
                        outline_ch.get("enemy_names", []),
                        entities_by_type.get("enemy", [])
                    ),
                    "objectives": [outline_ch.get("theme", "Complete chapter")],
                    "key_items": [],
                    "sequence_order": len(merged_chapters) + 1
                }
            
            merged_chapters.append(merged)
        
        # Generate quest line from merged chapters
        main_quest_line = self._generate_quest_line(merged_chapters)
        
        return {
            "title": outline_result.get("title", "Unknown Story"),
            "chapters": merged_chapters,
            "main_quest_line": main_quest_line,
            "side_quests": []
        }
    
    def _names_to_ids(
        self,
        names: List[str],
        entities: List[Dict[str, Any]]
    ) -> List[str]:
        """Convert entity names to IDs."""
        name_to_id = {e["name"].lower(): e["id"] for e in entities}
        
        ids = []
        for name in names:
            lower_name = name.lower()
            if lower_name in name_to_id:
                ids.append(name_to_id[lower_name])
            else:
                # Try partial match
                for entity in entities:
                    if lower_name in entity["name"].lower() or entity["name"].lower() in lower_name:
                        ids.append(entity["id"])
                        break
        
        return ids
    
    def _assign_chunks_to_chapters(
        self,
        quest_spine: QuestSpine,
        chunks: List[Dict[str, Any]],
        entities_by_type: Dict[str, List[Dict[str, Any]]]
    ) -> None:
        """
        Assign chunks to chapters based on entity mentions.
        
        This ensures each chapter has the relevant source material.
        """
        # Build entity name lookup
        entity_names = {}
        for entities in entities_by_type.values():
            for entity in entities:
                entity_names[entity["id"]] = entity["name"].lower()
                for alias in entity.get("aliases", []):
                    entity_names[entity["id"]] = alias.lower()
        
        # For each chunk, find which chapter(s) it belongs to
        for chunk in chunks:
            chunk_id = chunk.get("id", "")
            content = chunk.get("content", "").lower()
            
            if not content:
                continue
            
            # Check which chapters this chunk might belong to
            best_chapter = None
            best_score = 0
            
            for chapter in quest_spine.chapters:
                score = 0
                
                # Check for location mentions
                for loc_id in chapter.location_ids:
                    loc_name = entity_names.get(loc_id, loc_id).lower()
                    if loc_name in content:
                        score += 2
                
                # Check for character mentions
                for char_id in chapter.character_ids:
                    char_name = entity_names.get(char_id, char_id).lower()
                    if char_name in content:
                        score += 1
                
                # Check for enemy mentions
                for enemy_id in chapter.enemy_ids:
                    enemy_name = entity_names.get(enemy_id, enemy_id).lower()
                    if enemy_name in content:
                        score += 1
                
                if score > best_score:
                    best_score = score
                    best_chapter = chapter
            
            # Assign to best matching chapter, or first chapter if no match
            if best_chapter:
                if chunk_id not in best_chapter.source_chunk_ids:
                    best_chapter.source_chunk_ids.append(chunk_id)
                quest_spine.assign_chunks_to_chapter([chunk_id], best_chapter.id)
            elif quest_spine.chapters:
                first_chapter = quest_spine.chapters[0]
                if chunk_id not in first_chapter.source_chunk_ids:
                    first_chapter.source_chunk_ids.append(chunk_id)
                quest_spine.assign_chunks_to_chapter([chunk_id], first_chapter.id)
        
        # Log chunk distribution
        for chapter in quest_spine.chapters:
            logger.debug(f"Chapter '{chapter.title}': {len(chapter.source_chunk_ids)} chunks")
    
    # Backward compatibility method
    async def create_structure_simple(
        self,
        summary: str,
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> AgentResult:
        """
        Backward compatible method for simple structure creation.
        
        Use create_structure() for full functionality.
        """
        return await self.execute({
            "summary": summary,
            "entities": entities_by_type,
            "relationships": relationships
        })
