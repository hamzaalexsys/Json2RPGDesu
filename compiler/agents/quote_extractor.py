"""
Quote Extractor Agent for preserving authentic dialogue from source text.

This agent extracts memorable quotes and dialogue from the source material
to be used in the generated game scenes, preserving the author's voice.
"""

import asyncio
import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set

from compiler.agents.base import BaseAgent
from compiler.agents.context_manager import (
    ContextManager, ContextStrategy, ContextConfig, ResultAggregator
)

logger = logging.getLogger(__name__)


@dataclass
class ExtractedQuote:
    """Represents an extracted quote from the source text."""
    quote_id: str
    text: str
    speaker: Optional[str] = None
    context: str = ""
    chapter: Optional[str] = None
    emotion: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    usage_suggestions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "quote_id": self.quote_id,
            "text": self.text,
            "speaker": self.speaker,
            "context": self.context,
            "chapter": self.chapter,
            "emotion": self.emotion,
            "tags": self.tags,
            "usage_suggestions": self.usage_suggestions
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ExtractedQuote':
        return cls(
            quote_id=data.get("quote_id", ""),
            text=data.get("text", ""),
            speaker=data.get("speaker"),
            context=data.get("context", ""),
            chapter=data.get("chapter"),
            emotion=data.get("emotion"),
            tags=data.get("tags", []),
            usage_suggestions=data.get("usage_suggestions", [])
        )


@dataclass
class QuoteCollection:
    """Collection of quotes organized for game use."""
    quotes: List[ExtractedQuote] = field(default_factory=list)
    by_speaker: Dict[str, List[str]] = field(default_factory=dict)  # speaker -> quote_ids
    by_chapter: Dict[str, List[str]] = field(default_factory=dict)  # chapter -> quote_ids
    by_tag: Dict[str, List[str]] = field(default_factory=dict)      # tag -> quote_ids
    
    def add_quote(self, quote: ExtractedQuote) -> None:
        """Add a quote to the collection with indexing."""
        self.quotes.append(quote)
        
        # Index by speaker
        if quote.speaker:
            if quote.speaker not in self.by_speaker:
                self.by_speaker[quote.speaker] = []
            self.by_speaker[quote.speaker].append(quote.quote_id)
        
        # Index by chapter
        if quote.chapter:
            if quote.chapter not in self.by_chapter:
                self.by_chapter[quote.chapter] = []
            self.by_chapter[quote.chapter].append(quote.quote_id)
        
        # Index by tags
        for tag in quote.tags:
            if tag not in self.by_tag:
                self.by_tag[tag] = []
            self.by_tag[tag].append(quote.quote_id)
    
    def get_quote(self, quote_id: str) -> Optional[ExtractedQuote]:
        """Get a quote by ID."""
        for quote in self.quotes:
            if quote.quote_id == quote_id:
                return quote
        return None
    
    def get_quotes_for_speaker(self, speaker: str) -> List[ExtractedQuote]:
        """Get all quotes for a speaker."""
        quote_ids = self.by_speaker.get(speaker, [])
        return [q for q in self.quotes if q.quote_id in quote_ids]
    
    def get_quotes_for_tag(self, tag: str) -> List[ExtractedQuote]:
        """Get all quotes with a tag."""
        quote_ids = self.by_tag.get(tag, [])
        return [q for q in self.quotes if q.quote_id in quote_ids]
    
    def get_random_quote(
        self,
        speaker: Optional[str] = None,
        tag: Optional[str] = None
    ) -> Optional[ExtractedQuote]:
        """Get a random quote, optionally filtered."""
        import random
        candidates = self.quotes
        
        if speaker:
            candidates = [q for q in candidates if q.speaker == speaker]
        if tag:
            candidates = [q for q in candidates if tag in q.tags]
        
        return random.choice(candidates) if candidates else None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "quotes": [q.to_dict() for q in self.quotes],
            "by_speaker": self.by_speaker,
            "by_chapter": self.by_chapter,
            "by_tag": self.by_tag
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QuoteCollection':
        collection = cls()
        collection.quotes = [ExtractedQuote.from_dict(q) for q in data.get("quotes", [])]
        collection.by_speaker = data.get("by_speaker", {})
        collection.by_chapter = data.get("by_chapter", {})
        collection.by_tag = data.get("by_tag", {})
        return collection


class QuoteExtractorAgent(BaseAgent):
    """
    LLM agent that extracts quotes and dialogue from source text.
    
    Uses chunked processing to handle large texts, extracting:
    - Direct dialogue
    - Memorable lines
    - Character-defining quotes
    - Atmospheric descriptions
    
    The extracted quotes are tagged and indexed for easy use during
    scene generation.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._context_manager = ContextManager(
            ContextConfig(
                max_context_tokens=20000,
                max_chunk_tokens=6000,
                overlap_tokens=300
            ),
            self._client
        )
        self._seen_quotes: Set[str] = set()
    
    @property
    def agent_name(self) -> str:
        return "quote_extractor"
    
    def _build_user_prompt(self, text: str, context: Dict[str, Any]) -> str:
        """Build the extraction prompt."""
        chapter_info = ""
        if context.get('chapter'):
            chapter_info = f"\nChapter/Section: {context['chapter']}"
        
        chunk_info = ""
        if context.get('is_chunked'):
            chunk_info = f"\n(Processing chunk {context.get('chunk_index', 0) + 1} of {context.get('total_chunks', 1)})"
        
        return f"""Extract memorable quotes and dialogue from the following text.{chapter_info}{chunk_info}

For each quote, identify:
1. The exact quote text (preserve original wording)
2. The speaker (if identifiable)
3. Brief context (what's happening when this is said)
4. Emotional tone (e.g., dramatic, humorous, sad, inspiring)
5. Tags for categorization (e.g., "battle", "love", "wisdom", "threat")
6. Suggested uses in a game (e.g., "scene description", "NPC dialogue", "combat taunt")

Focus on:
- Direct dialogue that reveals character
- Memorable or quotable lines
- Atmospheric descriptions that could enhance scenes
- Character-defining moments
- Lines that would work well in an interactive game context

TEXT:
{text}

Return a JSON array of quotes with this structure:
[
  {{
    "text": "The exact quote",
    "speaker": "Character name or null",
    "context": "Brief description of when/where this is said",
    "emotion": "emotional tone",
    "tags": ["tag1", "tag2"],
    "usage_suggestions": ["how this could be used in the game"]
  }}
]

Extract at least 5 quotes if the text contains sufficient dialogue/memorable lines.
Return ONLY the JSON array, no other text."""
    
    async def extract_quotes(
        self,
        text: str,
        chapter: Optional[str] = None,
        entity_names: Optional[Dict[str, str]] = None
    ) -> QuoteCollection:
        """
        Extract quotes from text with automatic chunking.
        
        Args:
            text: Source text to extract from
            chapter: Optional chapter/section identifier
            entity_names: Map of entity IDs to names for speaker matching
            
        Returns:
            QuoteCollection with indexed quotes
        """
        self._seen_quotes.clear()
        
        context = {
            'chapter': chapter,
            'entity_names': entity_names or {}
        }
        
        result = await self._context_manager.process_with_fallback(
            content=text,
            processor=self._extract_chunk,
            context=context,
            strategy=ContextStrategy.PARALLEL,
            aggregator=self._aggregate_quotes
        )
        
        # Build collection from results
        collection = QuoteCollection()
        quote_counter = 0
        
        for chunk_quotes in result.results:
            if not chunk_quotes:
                continue
            for quote_data in chunk_quotes:
                # Generate quote ID
                quote_id = f"q_{chapter or 'main'}_{quote_counter:04d}"
                quote_counter += 1
                
                # Deduplicate by quote text
                quote_text = quote_data.get('text', '').strip()
                if not quote_text or quote_text in self._seen_quotes:
                    continue
                self._seen_quotes.add(quote_text)
                
                quote = ExtractedQuote(
                    quote_id=quote_id,
                    text=quote_text,
                    speaker=quote_data.get('speaker'),
                    context=quote_data.get('context', ''),
                    chapter=chapter,
                    emotion=quote_data.get('emotion'),
                    tags=quote_data.get('tags', []),
                    usage_suggestions=quote_data.get('usage_suggestions', [])
                )
                
                collection.add_quote(quote)
        
        logger.info(f"Extracted {len(collection.quotes)} unique quotes from {chapter or 'text'}")
        return collection
    
    async def _extract_chunk(
        self,
        content: str,
        context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract quotes from a single chunk."""
        system_prompt = """You are a literary analyst specializing in extracting memorable quotes and dialogue.
Your task is to identify quotes that would work well in an interactive narrative game.
Preserve the original wording exactly. Focus on quality over quantity."""
        
        user_prompt = self._build_user_prompt(content, context)
        
        try:
            response = await self._generate(system_prompt, user_prompt)
            quotes = self._extract_json_from_response(response)
            
            if isinstance(quotes, list):
                return quotes
            elif isinstance(quotes, dict) and 'quotes' in quotes:
                return quotes['quotes']
            else:
                return []
                
        except Exception as e:
            logger.error(f"Error extracting quotes: {e}")
            return []
    
    def _aggregate_quotes(self, chunk_results: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """Aggregate quotes from multiple chunks."""
        all_quotes = []
        seen_texts = set()
        
        for chunk_quotes in chunk_results:
            if not chunk_quotes:
                continue
            for quote in chunk_quotes:
                text = quote.get('text', '').strip().lower()
                if text and text not in seen_texts:
                    seen_texts.add(text)
                    all_quotes.append(quote)
        
        return all_quotes
    
    def _extract_json_from_response(self, response: str) -> Any:
        """Extract JSON from LLM response."""
        import json
        
        # Try direct parse
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON array in response
        match = re.search(r'\[[\s\S]*\]', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object
        match = re.search(r'\{[\s\S]*\}', response)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass
        
        logger.warning("Could not extract JSON from response")
        return []


class QuoteIntegrator:
    """
    Integrates extracted quotes into game scenes.
    
    Provides methods for:
    - Finding appropriate quotes for scenes
    - Matching quotes to NPCs
    - Adding quotes to scene descriptions
    """
    
    def __init__(self, quote_collection: QuoteCollection):
        self.collection = quote_collection
    
    def find_quotes_for_scene(
        self,
        scene_id: str,
        scene_description: str,
        npc_ids: Optional[List[str]] = None,
        max_quotes: int = 3
    ) -> List[ExtractedQuote]:
        """
        Find quotes appropriate for a scene.
        
        Args:
            scene_id: Scene identifier
            scene_description: Scene description text
            npc_ids: NPCs in the scene
            max_quotes: Maximum quotes to return
            
        Returns:
            List of matching quotes
        """
        candidates = []
        
        # Get quotes from NPCs in scene
        if npc_ids:
            for npc_id in npc_ids:
                candidates.extend(self.collection.get_quotes_for_speaker(npc_id))
        
        # Score by context similarity (simple keyword matching)
        scene_words = set(scene_description.lower().split())
        
        scored = []
        for quote in candidates or self.collection.quotes:
            score = 0
            
            # Score by context overlap
            context_words = set(quote.context.lower().split())
            score += len(scene_words & context_words)
            
            # Score by tag relevance
            for tag in quote.tags:
                if tag.lower() in scene_description.lower():
                    score += 2
            
            if score > 0 or not candidates:
                scored.append((score, quote))
        
        # Sort by score and return top matches
        scored.sort(key=lambda x: x[0], reverse=True)
        return [q for _, q in scored[:max_quotes]]
    
    def get_npc_greeting(
        self,
        npc_id: str,
        fallback: str = "Greetings, traveler."
    ) -> str:
        """Get a greeting quote for an NPC."""
        quotes = self.collection.get_quotes_for_speaker(npc_id)
        greeting_quotes = [q for q in quotes if 'greeting' in q.tags or 'introduction' in q.tags]
        
        if greeting_quotes:
            import random
            return random.choice(greeting_quotes).text
        elif quotes:
            # Use any quote as fallback
            return quotes[0].text
        return fallback
    
    def get_combat_taunt(
        self,
        enemy_id: str,
        fallback: str = "Prepare yourself!"
    ) -> str:
        """Get a combat taunt for an enemy."""
        quotes = self.collection.get_quotes_for_speaker(enemy_id)
        combat_quotes = [q for q in quotes if 'battle' in q.tags or 'threat' in q.tags or 'combat' in q.tags]
        
        if combat_quotes:
            import random
            return random.choice(combat_quotes).text
        return fallback
    
    def enhance_description(
        self,
        description: str,
        chapter: Optional[str] = None,
        style: str = "append"  # append, prepend, inline
    ) -> str:
        """
        Enhance a scene description with an appropriate quote.
        
        Args:
            description: Original description
            chapter: Chapter to draw quotes from
            style: How to add the quote
            
        Returns:
            Enhanced description
        """
        candidates = []
        if chapter:
            quote_ids = self.collection.by_chapter.get(chapter, [])
            candidates = [self.collection.get_quote(qid) for qid in quote_ids if self.collection.get_quote(qid)]
        
        # Filter to atmospheric quotes
        atmospheric = [q for q in candidates if 'atmosphere' in q.tags or 'description' in q.tags]
        
        if not atmospheric:
            atmospheric = candidates
        
        if not atmospheric:
            return description
        
        import random
        quote = random.choice(atmospheric)
        
        if style == "prepend":
            return f'"{quote.text}"\n\n{description}'
        elif style == "inline":
            return f'{description}\n\n"{quote.text}"'
        else:  # append
            return f'{description}\n\n"{quote.text}"'

