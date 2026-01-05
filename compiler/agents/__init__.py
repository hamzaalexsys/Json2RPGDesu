"""
Agent module for LLM-powered content generation.

Provides specialized agents for different aspects of story generation:
- Entity extraction
- Relationship mapping
- Narrative architecture
- Room/scene building
- NPC/dialogue generation
- Combat design
- Logic scripting
- Issue fixing
- Accuracy verification (source material validation)
"""

from .base import BaseAgent, AgentResult
from .entity_extractor import EntityExtractorAgent
from .relationship_mapper import RelationshipMapperAgent
from .narrative_architect import NarrativeArchitectAgent
from .room_builder import RoomBuilderAgent
from .npc_spawner import NPCSpawnerAgent
from .combat_designer import CombatDesignerAgent
from .logic_scripter import LogicScripterAgent
from .fixer import FixerAgent
from .accuracy_verifier import AccuracyVerifierAgent, AccuracyReport, VerificationResult

__all__ = [
    "BaseAgent",
    "AgentResult",
    "EntityExtractorAgent",
    "RelationshipMapperAgent",
    "NarrativeArchitectAgent",
    "RoomBuilderAgent",
    "NPCSpawnerAgent",
    "CombatDesignerAgent",
    "LogicScripterAgent",
    "FixerAgent",
    "AccuracyVerifierAgent",
    "AccuracyReport",
    "VerificationResult"
]

