"""
Accuracy Verifier Agent - Source Accuracy Verification

Verifies generated content against source material to ensure:
- NPC dialogue matches character personality from source
- Scene descriptions are faithful to the book
- Relationships accurately reflect the source material
- Entity coverage is complete

This agent helps catch "hallucinations" and ensures the game accurately
represents the original story.
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from enum import Enum

from compiler.config import get_config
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


class AccuracyLevel(Enum):
    """Accuracy assessment levels."""
    FAITHFUL = "faithful"          # Content closely matches source
    ACCEPTABLE = "acceptable"      # Minor liberties taken but consistent
    GENERIC = "generic"            # Content is generic, not source-specific
    CONTRADICTORY = "contradictory"  # Content contradicts source material


@dataclass
class VerificationResult:
    """Result of a single verification check."""
    entity_id: str
    entity_type: str
    accuracy_level: AccuracyLevel
    accuracy_score: float  # 0.0 to 1.0
    issues: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    source_evidence: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "entity_type": self.entity_type,
            "accuracy_level": self.accuracy_level.value,
            "accuracy_score": self.accuracy_score,
            "issues": self.issues,
            "suggestions": self.suggestions,
            "source_evidence": self.source_evidence
        }


@dataclass
class AccuracyReport:
    """Complete accuracy verification report."""
    overall_score: float
    dialogue_accuracy: float
    scene_accuracy: float
    relationship_accuracy: float
    entity_coverage: float
    verification_results: List[VerificationResult] = field(default_factory=list)
    critical_issues: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_score": self.overall_score,
            "dialogue_accuracy": self.dialogue_accuracy,
            "scene_accuracy": self.scene_accuracy,
            "relationship_accuracy": self.relationship_accuracy,
            "entity_coverage": self.entity_coverage,
            "verification_results": [v.to_dict() for v in self.verification_results],
            "critical_issues": self.critical_issues,
            "recommendations": self.recommendations
        }


class AccuracyVerifierAgent(BaseAgent):
    """
    Agent for verifying generated content against source material.
    
    Performs verification on:
    - NPC dialogues (match character voice/personality)
    - Scene descriptions (match source locations)
    - Relationships (match source evidence)
    - Entity coverage (all entities represented)
    
    Example:
        agent = AccuracyVerifierAgent()
        
        # Verify NPC dialogue
        result = await agent.verify_npc_dialogue(
            npc_id="frodo_baggins",
            dialogue_scenes=[...],
            source_chunks=[...]
        )
        
        # Full verification
        report = await agent.verify_all(
            generated_scenes={...},
            source_chunks=[...],
            entities=[...],
            relationships=[...]
        )
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._config = get_config()
    
    @property
    def agent_name(self) -> str:
        return "accuracy_verifier"
    
    def _build_user_prompt(self, context: Dict[str, Any]) -> str:
        """Build verification prompt."""
        verification_type = context.get("verification_type", "general")
        
        if verification_type == "dialogue":
            return self._build_dialogue_verification_prompt(context)
        elif verification_type == "scene":
            return self._build_scene_verification_prompt(context)
        elif verification_type == "relationship":
            return self._build_relationship_verification_prompt(context)
        else:
            return self._build_general_verification_prompt(context)
    
    def _build_dialogue_verification_prompt(self, context: Dict[str, Any]) -> str:
        """Build prompt for dialogue verification."""
        npc_id = context.get("npc_id", "unknown")
        npc_name = context.get("npc_name", npc_id)
        dialogue_scenes = context.get("dialogue_scenes", [])
        source_chunks = context.get("source_chunks", [])
        
        # Format dialogue scenes
        dialogue_text = ""
        for i, scene in enumerate(dialogue_scenes[:5]):  # Sample up to 5
            dialogue_text += f"\nDialogue {i+1}:\n"
            desc = scene.get("description", {})
            if isinstance(desc, dict):
                dialogue_text += f"  {desc.get('text', '')}\n"
            else:
                dialogue_text += f"  {desc}\n"
            for choice in scene.get("choices", [])[:3]:
                dialogue_text += f"  Choice: {choice.get('text', '')}\n"
        
        # Format source material
        source_text = "\n---\n".join(source_chunks[:5])
        
        return f"""DIALOGUE VERIFICATION for character: {npc_name} ({npc_id})

SOURCE MATERIAL about {npc_name}:
{source_text[:6000]}

GENERATED DIALOGUE:
{dialogue_text}

TASK: Verify if the generated dialogue is FAITHFUL to the source material.

Analyze:
1. Does the dialogue match the character's voice and personality from the source?
2. Are there any statements that CONTRADICT the source material?
3. Does the dialogue use authentic phrases/mannerisms from the source?
4. Is the dialogue generic or specifically drawn from the character's portrayal?

Output JSON:
{{
    "accuracy_level": "faithful|acceptable|generic|contradictory",
    "accuracy_score": 0.0-1.0,
    "issues": ["list of specific issues found"],
    "source_evidence": ["quotes from source supporting assessment"],
    "suggestions": ["suggestions for improvement"]
}}"""
    
    def _build_scene_verification_prompt(self, context: Dict[str, Any]) -> str:
        """Build prompt for scene/location verification."""
        location_id = context.get("location_id", "unknown")
        location_name = context.get("location_name", location_id)
        generated_scene = context.get("generated_scene", {})
        source_chunks = context.get("source_chunks", [])
        
        # Format generated scene
        scene_text = ""
        desc = generated_scene.get("description", {})
        if isinstance(desc, dict):
            scene_text = desc.get("text", "")
        else:
            scene_text = str(desc)
        
        # Format source material
        source_text = "\n---\n".join(source_chunks[:5])
        
        return f"""SCENE VERIFICATION for location: {location_name} ({location_id})

SOURCE MATERIAL about {location_name}:
{source_text[:6000]}

GENERATED SCENE DESCRIPTION:
{scene_text}

TASK: Verify if the scene description is FAITHFUL to the source material.

Analyze:
1. Does the scene capture the atmosphere described in the source?
2. Are physical details (architecture, environment) accurate?
3. Does it include key elements mentioned in the source?
4. Are there any CONTRADICTIONS with the source?

Output JSON:
{{
    "accuracy_level": "faithful|acceptable|generic|contradictory",
    "accuracy_score": 0.0-1.0,
    "issues": ["list of specific issues found"],
    "source_evidence": ["quotes from source supporting assessment"],
    "suggestions": ["suggestions for improvement"]
}}"""
    
    def _build_relationship_verification_prompt(self, context: Dict[str, Any]) -> str:
        """Build prompt for relationship verification."""
        relationships = context.get("relationships", [])
        source_chunks = context.get("source_chunks", [])
        entity_names = context.get("entity_names", {})
        
        # Format relationships
        rel_text = ""
        for rel in relationships[:20]:
            source_name = entity_names.get(rel.get("source"), rel.get("source"))
            target_name = entity_names.get(rel.get("target"), rel.get("target"))
            rel_type = rel.get("type", "related_to")
            rel_text += f"- {source_name} --[{rel_type}]--> {target_name}\n"
        
        # Format source material
        source_text = "\n---\n".join(source_chunks[:5])
        
        return f"""RELATIONSHIP VERIFICATION

EXTRACTED RELATIONSHIPS:
{rel_text}

SOURCE MATERIAL:
{source_text[:6000]}

TASK: Verify if the extracted relationships are ACCURATE according to the source.

Analyze:
1. Which relationships are clearly supported by the source material?
2. Which relationships are UNSUPPORTED or contradicted by the source?
3. Are there important relationships MISSING from the extraction?
4. Are relationship types correctly classified?

Output JSON:
{{
    "accuracy_level": "faithful|acceptable|generic|contradictory",
    "accuracy_score": 0.0-1.0,
    "accurate_relationships": ["list of relationship IDs that are accurate"],
    "inaccurate_relationships": ["list of relationship IDs that are problematic"],
    "missing_relationships": ["list of important missing relationships"],
    "issues": ["list of specific issues"],
    "suggestions": ["suggestions for improvement"]
}}"""
    
    def _build_general_verification_prompt(self, context: Dict[str, Any]) -> str:
        """Build prompt for general content verification."""
        content = context.get("content", "")
        source_chunks = context.get("source_chunks", [])
        content_type = context.get("content_type", "unknown")
        
        source_text = "\n---\n".join(source_chunks[:5])
        
        return f"""CONTENT VERIFICATION ({content_type})

SOURCE MATERIAL:
{source_text[:6000]}

GENERATED CONTENT:
{content[:3000]}

TASK: Verify if the generated content is faithful to the source material.

Output JSON:
{{
    "accuracy_level": "faithful|acceptable|generic|contradictory",
    "accuracy_score": 0.0-1.0,
    "issues": ["list of specific issues"],
    "suggestions": ["suggestions for improvement"]
}}"""
    
    async def _process_response(
        self,
        response: LLMResponse,
        context: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process verification response."""
        data = extract_json(response.content)
        
        if not data:
            raise ValueError("Failed to extract JSON from verification response")
        
        # Normalize accuracy level
        accuracy_level = data.get("accuracy_level", "generic").lower()
        valid_levels = ["faithful", "acceptable", "generic", "contradictory"]
        if accuracy_level not in valid_levels:
            accuracy_level = "generic"
        
        data["accuracy_level"] = accuracy_level
        
        # Ensure score is in valid range
        score = data.get("accuracy_score", 0.5)
        data["accuracy_score"] = max(0.0, min(1.0, float(score)))
        
        # Ensure lists exist
        for key in ["issues", "suggestions", "source_evidence"]:
            if key not in data:
                data[key] = []
        
        return data
    
    async def verify_npc_dialogue(
        self,
        npc_id: str,
        npc_name: str,
        dialogue_scenes: List[Dict[str, Any]],
        source_chunks: List[str]
    ) -> VerificationResult:
        """
        Verify NPC dialogue against source material.
        
        Args:
            npc_id: NPC entity ID
            npc_name: NPC display name
            dialogue_scenes: Generated dialogue scenes
            source_chunks: Relevant source text chunks
            
        Returns:
            VerificationResult with accuracy assessment
        """
        logger.info(f"Verifying dialogue for NPC: {npc_name}")
        
        result = await self.execute({
            "verification_type": "dialogue",
            "npc_id": npc_id,
            "npc_name": npc_name,
            "dialogue_scenes": dialogue_scenes,
            "source_chunks": source_chunks
        })
        
        if not result.success:
            return VerificationResult(
                entity_id=npc_id,
                entity_type="character",
                accuracy_level=AccuracyLevel.GENERIC,
                accuracy_score=0.5,
                issues=[f"Verification failed: {result.error}"]
            )
        
        data = result.data
        return VerificationResult(
            entity_id=npc_id,
            entity_type="character",
            accuracy_level=AccuracyLevel(data["accuracy_level"]),
            accuracy_score=data["accuracy_score"],
            issues=data.get("issues", []),
            suggestions=data.get("suggestions", []),
            source_evidence=data.get("source_evidence", [])
        )
    
    async def verify_scene_description(
        self,
        location_id: str,
        location_name: str,
        generated_scene: Dict[str, Any],
        source_chunks: List[str]
    ) -> VerificationResult:
        """
        Verify scene description against source material.
        
        Args:
            location_id: Location entity ID
            location_name: Location display name
            generated_scene: Generated scene data
            source_chunks: Relevant source text chunks
            
        Returns:
            VerificationResult with accuracy assessment
        """
        logger.info(f"Verifying scene for location: {location_name}")
        
        result = await self.execute({
            "verification_type": "scene",
            "location_id": location_id,
            "location_name": location_name,
            "generated_scene": generated_scene,
            "source_chunks": source_chunks
        })
        
        if not result.success:
            return VerificationResult(
                entity_id=location_id,
                entity_type="location",
                accuracy_level=AccuracyLevel.GENERIC,
                accuracy_score=0.5,
                issues=[f"Verification failed: {result.error}"]
            )
        
        data = result.data
        return VerificationResult(
            entity_id=location_id,
            entity_type="location",
            accuracy_level=AccuracyLevel(data["accuracy_level"]),
            accuracy_score=data["accuracy_score"],
            issues=data.get("issues", []),
            suggestions=data.get("suggestions", []),
            source_evidence=data.get("source_evidence", [])
        )
    
    async def verify_relationships(
        self,
        relationships: List[Dict[str, Any]],
        source_chunks: List[str],
        entity_names: Dict[str, str]
    ) -> VerificationResult:
        """
        Verify extracted relationships against source material.
        
        Args:
            relationships: Extracted relationships
            source_chunks: Relevant source text chunks
            entity_names: Mapping of entity IDs to names
            
        Returns:
            VerificationResult with accuracy assessment
        """
        logger.info(f"Verifying {len(relationships)} relationships")
        
        result = await self.execute({
            "verification_type": "relationship",
            "relationships": relationships,
            "source_chunks": source_chunks,
            "entity_names": entity_names
        })
        
        if not result.success:
            return VerificationResult(
                entity_id="relationships",
                entity_type="relationship_set",
                accuracy_level=AccuracyLevel.GENERIC,
                accuracy_score=0.5,
                issues=[f"Verification failed: {result.error}"]
            )
        
        data = result.data
        return VerificationResult(
            entity_id="relationships",
            entity_type="relationship_set",
            accuracy_level=AccuracyLevel(data["accuracy_level"]),
            accuracy_score=data["accuracy_score"],
            issues=data.get("issues", []),
            suggestions=data.get("suggestions", []),
            source_evidence=data.get("source_evidence", [])
        )
    
    async def verify_entity_coverage(
        self,
        entities: List[Dict[str, Any]],
        scenes: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Verify that all entities appear in at least one scene.
        
        Args:
            entities: All extracted entities
            scenes: Generated scenes
            
        Returns:
            Coverage report
        """
        logger.info(f"Verifying entity coverage: {len(entities)} entities, {len(scenes)} scenes")
        
        # Collect all entity IDs mentioned in scenes
        mentioned_ids = set()
        
        for scene_id, scene in scenes.items():
            if scene_id == "config" or not isinstance(scene, dict):
                continue
            
            # Check scene ID for entity references
            for entity in entities:
                entity_id = entity.get("id", "")
                entity_name = entity.get("name", "").lower()
                
                # Check if entity appears in scene
                if entity_id in scene_id:
                    mentioned_ids.add(entity_id)
                    continue
                
                # Check description
                desc = scene.get("description", {})
                desc_text = desc.get("text", "") if isinstance(desc, dict) else str(desc)
                if entity_name in desc_text.lower():
                    mentioned_ids.add(entity_id)
                    continue
                
                # Check choices
                for choice in scene.get("choices", []):
                    if entity_name in choice.get("text", "").lower():
                        mentioned_ids.add(entity_id)
                        break
        
        # Calculate coverage
        total = len(entities)
        mentioned = len(mentioned_ids)
        missing = [e for e in entities if e.get("id") not in mentioned_ids]
        
        coverage = mentioned / total if total > 0 else 1.0
        
        # Group missing by type
        missing_by_type: Dict[str, List[str]] = {}
        for entity in missing:
            etype = entity.get("type", "unknown")
            if etype not in missing_by_type:
                missing_by_type[etype] = []
            missing_by_type[etype].append(entity.get("name", entity.get("id")))
        
        return {
            "total_entities": total,
            "mentioned_entities": mentioned,
            "coverage_percent": coverage * 100,
            "missing_entities": len(missing),
            "missing_by_type": missing_by_type,
            "issues": [
                f"Missing {len(missing_by_type.get(t, []))} {t}(s) from scenes"
                for t in missing_by_type.keys()
            ] if missing else []
        }
    
    async def generate_accuracy_report(
        self,
        scenes: Dict[str, Any],
        source_chunks: List[Dict[str, Any]],
        entities: List[Dict[str, Any]],
        relationships: List[Dict[str, Any]]
    ) -> AccuracyReport:
        """
        Generate a complete accuracy verification report.
        
        Args:
            scenes: All generated scenes
            source_chunks: All source text chunks
            entities: All extracted entities
            relationships: All extracted relationships
            
        Returns:
            Complete AccuracyReport
        """
        config = self._config.accuracy
        
        if not config.enabled:
            logger.info("Accuracy verification disabled in config")
            return AccuracyReport(
                overall_score=1.0,
                dialogue_accuracy=1.0,
                scene_accuracy=1.0,
                relationship_accuracy=1.0,
                entity_coverage=1.0,
                recommendations=["Accuracy verification was disabled"]
            )
        
        logger.info("Generating accuracy verification report...")
        
        verification_results: List[VerificationResult] = []
        critical_issues: List[str] = []
        
        # Get source chunk texts
        chunk_texts = [c.get("content", "") for c in source_chunks]
        
        # Build entity name lookup
        entity_names = {e["id"]: e.get("name", e["id"]) for e in entities}
        
        # Sample entities for verification based on sample_rate
        import random
        sample_size = int(len(entities) * config.sample_rate)
        
        # Verify dialogues (sample NPCs)
        dialogue_scores = []
        characters = [e for e in entities if e.get("type") == "character"]
        sampled_chars = random.sample(characters, min(sample_size, len(characters)))
        
        if config.verify_dialogues and sampled_chars:
            logger.info(f"Verifying {len(sampled_chars)} character dialogues...")
            
            for char in sampled_chars:
                char_id = char["id"]
                char_name = char.get("name", char_id)
                
                # Find dialogue scenes for this character
                dialogue_scenes = [
                    scenes[sid] for sid in scenes
                    if char_id in sid or "dialogue" in sid.lower()
                    and isinstance(scenes.get(sid), dict)
                ][:3]
                
                if not dialogue_scenes:
                    continue
                
                # Get relevant source chunks (those mentioning this character)
                char_chunks = [
                    c for c in chunk_texts
                    if char_name.lower() in c.lower()
                ][:config.max_verification_chunks]
                
                if not char_chunks:
                    continue
                
                result = await self.verify_npc_dialogue(
                    char_id, char_name, dialogue_scenes, char_chunks
                )
                verification_results.append(result)
                dialogue_scores.append(result.accuracy_score)
                
                if result.accuracy_level == AccuracyLevel.CONTRADICTORY:
                    critical_issues.append(f"Character '{char_name}' dialogue contradicts source")
        
        # Verify scenes (sample locations)
        scene_scores = []
        locations = [e for e in entities if e.get("type") == "location"]
        sampled_locs = random.sample(locations, min(sample_size, len(locations)))
        
        if config.verify_scenes and sampled_locs:
            logger.info(f"Verifying {len(sampled_locs)} location scenes...")
            
            for loc in sampled_locs:
                loc_id = loc["id"]
                loc_name = loc.get("name", loc_id)
                
                # Find scene for this location
                loc_scene = None
                for sid in scenes:
                    if loc_id in sid and isinstance(scenes.get(sid), dict):
                        loc_scene = scenes[sid]
                        break
                
                if not loc_scene:
                    continue
                
                # Get relevant source chunks
                loc_chunks = [
                    c for c in chunk_texts
                    if loc_name.lower() in c.lower()
                ][:config.max_verification_chunks]
                
                if not loc_chunks:
                    continue
                
                result = await self.verify_scene_description(
                    loc_id, loc_name, loc_scene, loc_chunks
                )
                verification_results.append(result)
                scene_scores.append(result.accuracy_score)
                
                if result.accuracy_level == AccuracyLevel.CONTRADICTORY:
                    critical_issues.append(f"Location '{loc_name}' description contradicts source")
        
        # Verify relationships
        relationship_score = 1.0
        if config.verify_relationships and relationships:
            logger.info(f"Verifying {len(relationships)} relationships...")
            
            result = await self.verify_relationships(
                relationships[:50],  # Sample relationships
                chunk_texts[:10],
                entity_names
            )
            verification_results.append(result)
            relationship_score = result.accuracy_score
            
            if result.accuracy_level == AccuracyLevel.CONTRADICTORY:
                critical_issues.extend(result.issues)
        
        # Verify entity coverage
        coverage_result = await self.verify_entity_coverage(entities, scenes)
        entity_coverage = coverage_result["coverage_percent"] / 100
        
        if coverage_result["missing_entities"] > len(entities) * 0.2:
            critical_issues.append(
                f"Low entity coverage: {coverage_result['missing_entities']} entities "
                f"missing from scenes ({coverage_result['coverage_percent']:.1f}%)"
            )
        
        # Calculate averages
        dialogue_accuracy = sum(dialogue_scores) / len(dialogue_scores) if dialogue_scores else 1.0
        scene_accuracy = sum(scene_scores) / len(scene_scores) if scene_scores else 1.0
        
        # Overall score (weighted average)
        overall_score = (
            dialogue_accuracy * 0.3 +
            scene_accuracy * 0.3 +
            relationship_score * 0.2 +
            entity_coverage * 0.2
        )
        
        # Generate recommendations
        recommendations = []
        
        if dialogue_accuracy < config.min_accuracy_score:
            recommendations.append(
                f"Dialogue accuracy ({dialogue_accuracy:.1%}) below threshold. "
                "Consider regenerating NPC dialogues with more source context."
            )
        
        if scene_accuracy < config.min_accuracy_score:
            recommendations.append(
                f"Scene accuracy ({scene_accuracy:.1%}) below threshold. "
                "Consider adding more source material to scene descriptions."
            )
        
        if entity_coverage < 0.8:
            recommendations.append(
                f"Entity coverage ({entity_coverage:.1%}) is low. "
                "Some entities don't appear in any scenes."
            )
        
        logger.info(f"Accuracy report complete: overall={overall_score:.1%}")
        
        return AccuracyReport(
            overall_score=overall_score,
            dialogue_accuracy=dialogue_accuracy,
            scene_accuracy=scene_accuracy,
            relationship_accuracy=relationship_score,
            entity_coverage=entity_coverage,
            verification_results=verification_results,
            critical_issues=critical_issues,
            recommendations=recommendations
        )

