"""
Narrative Architect Agent - Phase 3

Creates the quest spine - high-level story structure with chapters.
"""

import traceback
from typing import Optional, Dict, Any, List

from compiler.llm.client import LLMResponse
from compiler.llm.response_parser import extract_json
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
    
    Outputs:
    - Chapter/act breakdown
    - Main quest line
    - Side quests
    - Location sequence
    
    Example:
        agent = NarrativeArchitectAgent()
        result = await agent.execute({
            "summary": "Book summary...",
            "entities": {...},
            "relationships": [...]
        })
        
        if result.success:
            chapters = result.data["chapters"]
    """
    
    @property
    def agent_name(self) -> str:
        return "narrative_architect"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build the narrative structure prompt."""
        summary = context.get("summary", "")
        entities = context.get("entities", {})
        relationships = context.get("relationships", [])
        
        prompt = f"STORY SUMMARY:\n{summary}\n\n"
        
        # Format key entities
        if entities:
            prompt += "KEY ENTITIES:\n"
            for entity_type, entity_list in entities.items():
                if entity_list:
                    names = [e["name"] for e in entity_list[:10]]  # Limit to 10 per type
                    prompt += f"- {entity_type.title()}: {', '.join(names)}\n"
            prompt += "\n"
        
        # Add key relationships
        if relationships:
            prompt += "KEY RELATIONSHIPS:\n"
            for rel in relationships[:20]:  # Limit to 20
                prompt += f"- {rel['source']} {rel['type'].replace('_', ' ')} {rel['target']}\n"
            prompt += "\n"
        
        prompt += """TASK: Create a narrative structure for a game adaptation.
Include:
1. Chapter breakdown with locations and objectives
2. Main quest progression
3. Optional side quests

Output valid JSON."""
        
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
        
        # Normalize chapters
        normalized_chapters = []
        for i, chapter in enumerate(data.get("chapters", [])):
            normalized = self._normalize_chapter(chapter, i + 1)
            normalized_chapters.append(normalized)
        
        data["chapters"] = normalized_chapters
        
        # Ensure main quest line exists
        if "main_quest_line" not in data:
            data["main_quest_line"] = self._generate_quest_line(normalized_chapters)
        
        # Ensure side quests is at least an empty list
        if "side_quests" not in data:
            data["side_quests"] = []
        
        logger.info(f"Created narrative with {len(normalized_chapters)} chapters")
        return data
    
    def _normalize_chapter(self, chapter: Dict[str, Any], default_order: int) -> Dict[str, Any]:
        """Normalize chapter data."""
        chapter_id = chapter.get("id", f"chapter_{default_order}")
        
        return {
            "id": chapter_id,
            "title": chapter.get("title", f"Chapter {default_order}"),
            "description": chapter.get("description", ""),
            "locations": chapter.get("locations", []),
            "characters": chapter.get("characters", []),
            "key_items": chapter.get("key_items", []),
            "objectives": chapter.get("objectives", []),
            "sequence_order": chapter.get("sequence_order", default_order),
            "is_optional": chapter.get("is_optional", False),
            "unlock_condition": chapter.get("unlock_condition"),
            "estimated_scenes": chapter.get("estimated_scenes", 5)
        }
    
    def _generate_quest_line(self, chapters: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate main quest line from chapters."""
        quest_line = []
        
        for i, chapter in enumerate(chapters):
            step = {
                "step": i + 1,
                "chapter_id": chapter["id"],
                "objective": chapter["objectives"][0] if chapter["objectives"] else chapter["title"],
                "success_leads_to": chapters[i + 1]["id"] if i < len(chapters) - 1 else "end",
                "failure_leads_to": f"retry_{chapter['id']}"
            }
            quest_line.append(step)
        
        return quest_line
    
    async def create_structure(
        self,
        summary: str,
        entities_by_type: Dict[str, List[Dict[str, Any]]],
        relationships: List[Dict[str, Any]]
    ) -> AgentResult:
        """
        Create the full narrative structure.
        
        Args:
            summary: Story summary or full text (will be truncated)
            entities_by_type: Entities grouped by type
            relationships: Entity relationships
            
        Returns:
            AgentResult with narrative structure
        """
        # Truncate summary if needed
        if len(summary) > 8000:
            summary = summary[:8000] + "..."
        
        return await self.execute({
            "summary": summary,
            "entities": entities_by_type,
            "relationships": relationships
        })

