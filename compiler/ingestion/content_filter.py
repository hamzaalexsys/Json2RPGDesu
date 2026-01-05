"""
Content filter for removing irrelevant sections from PDF/book content.

Filters out:
- Table of contents
- Preface/Introduction/Foreword (unless they contain story content)
- Author biography
- Copyright notices
- Acknowledgments
- Index
- Appendices (unless relevant)
- Page numbers and headers/footers
"""

import re
import logging
from typing import List, Tuple, Optional, Set
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class FilterResult:
    """Result of content filtering."""
    filtered_text: str
    original_length: int
    filtered_length: int
    sections_removed: List[str]
    
    @property
    def reduction_percent(self) -> float:
        if self.original_length == 0:
            return 0
        return (1 - self.filtered_length / self.original_length) * 100


class ContentFilter:
    """
    Filters irrelevant content from books/PDFs.
    
    Identifies and removes non-story content while preserving
    the actual narrative.
    
    Example:
        filter = ContentFilter()
        result = filter.filter(pdf_text)
        
        print(f"Removed {result.reduction_percent:.1f}% of content")
        story_text = result.filtered_text
    """
    
    # Patterns for section headers to remove (case-insensitive)
    SKIP_SECTION_PATTERNS = [
        r'^table\s+of\s+contents?\s*$',
        r'^contents?\s*$',
        r'^preface\s*$',
        r'^foreword\s*$', 
        r'^introduction\s*$',
        r'^about\s+the\s+author\s*$',
        r'^author\s+bio(?:graphy)?\s*$',
        r'^acknowledgment?s?\s*$',
        r'^copyright\s*$',
        r'^legal\s+notice\s*$',
        r'^dedication\s*$',
        r'^index\s*$',
        r'^appendix\s*[a-z]?\s*$',
        r'^glossary\s*$',
        r'^bibliography\s*$',
        r'^references?\s*$',
        r'^notes?\s*$',
        r'^endnotes?\s*$',
        r'^footnotes?\s*$',
        r'^also\s+by\s+(?:this\s+)?(?:the\s+)?author\s*$',
        r'^other\s+(?:books|works)\s+by\s*$',
        r'^praise\s+for\s*$',
        r'^reviews?\s*$',
        r'^blurb\s*$',
        r'^summary\s*$',  # Often at the back of the book
        r'^synopsis\s*$',
    ]
    
    # Patterns that indicate story content is starting (case-insensitive)
    STORY_START_PATTERNS = [
        r'^chapter\s+(?:one|1|i)\b',
        r'^part\s+(?:one|1|i)\b',
        r'^prologue\b',
        r'^book\s+(?:one|1|i)\b',
        r'^\s*\*\s*\*\s*\*\s*$',  # Scene break often starts narrative
    ]
    
    # Patterns that indicate story content is ending
    STORY_END_PATTERNS = [
        r'^epilogue\s*$',
        r'^the\s+end\s*$',
        r'^fin\s*$',
        r'^afterword\s*$',
    ]
    
    # Noise patterns to always remove
    NOISE_PATTERNS = [
        r'^\s*page\s*\d+\s*$',  # Page numbers
        r'^\s*\d+\s*$',  # Standalone numbers (page numbers)
        r'^\s*-\s*\d+\s*-\s*$',  # Page numbers with dashes
        r'^\s*\[\s*\d+\s*\]\s*$',  # Bracketed numbers
        r'^©\s*\d{4}',  # Copyright lines
        r'^all\s+rights\s+reserved',
        r'^isbn[\s:-]*[\d-]+',
        r'^printed\s+in\s+',
        r'^first\s+(?:edition|printing|published)',
        r'^published\s+by\s+',
        r'^\s*www\.\S+\s*$',  # URLs on their own line
        r'^\s*http[s]?://\S+\s*$',
    ]
    
    def __init__(
        self,
        aggressive: bool = False,
        keep_prologue_epilogue: bool = True,
        min_section_length: int = 100
    ):
        """
        Initialize the content filter.
        
        Args:
            aggressive: If True, removes more aggressively (may lose some content)
            keep_prologue_epilogue: Keep prologue/epilogue as story content
            min_section_length: Minimum characters for a section to be kept
        """
        self.aggressive = aggressive
        self.keep_prologue_epilogue = keep_prologue_epilogue
        self.min_section_length = min_section_length
        
        # Compile patterns
        self._skip_patterns = [
            re.compile(p, re.IGNORECASE | re.MULTILINE) 
            for p in self.SKIP_SECTION_PATTERNS
        ]
        self._story_start_patterns = [
            re.compile(p, re.IGNORECASE | re.MULTILINE)
            for p in self.STORY_START_PATTERNS
        ]
        self._story_end_patterns = [
            re.compile(p, re.IGNORECASE | re.MULTILINE)
            for p in self.STORY_END_PATTERNS
        ]
        self._noise_patterns = [
            re.compile(p, re.IGNORECASE | re.MULTILINE)
            for p in self.NOISE_PATTERNS
        ]
    
    def filter(self, text: str) -> FilterResult:
        """
        Filter irrelevant content from text.
        
        Args:
            text: Full text content to filter
            
        Returns:
            FilterResult with filtered text and statistics
        """
        original_length = len(text)
        sections_removed = []
        
        # Step 1: Remove noise patterns (always)
        filtered = self._remove_noise(text)
        
        # Step 2: Split into sections and analyze
        sections = self._split_into_sections(filtered)
        
        # Step 3: Find story boundaries
        story_start_idx, story_end_idx = self._find_story_boundaries(sections)
        
        # Step 4: Filter sections
        kept_sections = []
        for i, (header, content) in enumerate(sections):
            should_keep, reason = self._should_keep_section(
                header, content, i, story_start_idx, story_end_idx
            )
            
            if should_keep:
                if header:
                    kept_sections.append(f"{header}\n{content}")
                else:
                    kept_sections.append(content)
            else:
                sections_removed.append(f"{header or '(no header)'}: {reason}")
        
        filtered_text = "\n\n".join(kept_sections)
        
        # Step 5: Clean up extra whitespace
        filtered_text = self._clean_whitespace(filtered_text)
        
        result = FilterResult(
            filtered_text=filtered_text,
            original_length=original_length,
            filtered_length=len(filtered_text),
            sections_removed=sections_removed
        )
        
        if sections_removed:
            logger.info(
                f"Content filter removed {len(sections_removed)} sections "
                f"({result.reduction_percent:.1f}% reduction)"
            )
            for removed in sections_removed[:5]:
                logger.debug(f"  Removed: {removed[:50]}...")
        
        return result
    
    def _remove_noise(self, text: str) -> str:
        """Remove noise patterns like page numbers."""
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            is_noise = False
            for pattern in self._noise_patterns:
                if pattern.match(line.strip()):
                    is_noise = True
                    break
            
            if not is_noise:
                cleaned_lines.append(line)
        
        return '\n'.join(cleaned_lines)
    
    def _split_into_sections(self, text: str) -> List[Tuple[str, str]]:
        """
        Split text into sections based on headers.
        
        Returns list of (header, content) tuples.
        """
        # Pattern for section headers (all caps, title case, or markdown style)
        header_pattern = re.compile(
            r'^(?:'
            r'(?:#{1,3}\s+)?'  # Optional markdown
            r'(?:'
            r'[A-Z][A-Z\s]{2,}(?:\d+)?|'  # ALL CAPS
            r'(?:Chapter|Part|Book|Section|Prologue|Epilogue|Appendix)\s+\S+'  # Standard headers
            r')'
            r')\s*$',
            re.MULTILINE
        )
        
        sections = []
        last_end = 0
        current_header = None
        
        for match in header_pattern.finditer(text):
            # Save previous section
            if last_end < match.start():
                content = text[last_end:match.start()].strip()
                sections.append((current_header, content))
            
            current_header = match.group().strip()
            last_end = match.end()
        
        # Add final section
        if last_end < len(text):
            content = text[last_end:].strip()
            sections.append((current_header, content))
        
        return [(h, c) for h, c in sections if c]
    
    def _find_story_boundaries(
        self, 
        sections: List[Tuple[str, str]]
    ) -> Tuple[int, int]:
        """Find where the actual story starts and ends."""
        story_start = 0
        story_end = len(sections)
        
        # Find story start
        for i, (header, content) in enumerate(sections):
            header_lower = (header or "").lower()
            
            # Check for explicit story start markers
            for pattern in self._story_start_patterns:
                if pattern.search(header_lower):
                    story_start = i
                    break
            
            # If we find a skip section before story starts, keep looking
            if self._is_skip_section(header):
                story_start = i + 1
        
        # Find story end
        for i in range(len(sections) - 1, story_start, -1):
            header, content = sections[i]
            header_lower = (header or "").lower()
            
            # Check for explicit story end markers
            for pattern in self._story_end_patterns:
                if pattern.search(header_lower):
                    story_end = i + 1  # Include epilogue/afterword
                    break
            
            # If we find a skip section at the end, exclude it
            if self._is_skip_section(header):
                story_end = i
                break
        
        return story_start, story_end
    
    def _is_skip_section(self, header: Optional[str]) -> bool:
        """Check if a header indicates a section to skip."""
        if not header:
            return False
        
        header_stripped = header.strip()
        for pattern in self._skip_patterns:
            if pattern.match(header_stripped):
                return True
        
        return False
    
    def _should_keep_section(
        self,
        header: Optional[str],
        content: str,
        index: int,
        story_start: int,
        story_end: int
    ) -> Tuple[bool, str]:
        """
        Determine if a section should be kept.
        
        Returns (should_keep, reason_if_removed).
        """
        # Always skip sections marked for skipping
        if self._is_skip_section(header):
            # Exception: keep prologue/epilogue if configured
            header_lower = (header or "").lower()
            if self.keep_prologue_epilogue:
                if "prologue" in header_lower or "epilogue" in header_lower:
                    return True, ""
            return False, "skip_section_pattern"
        
        # Skip sections outside story boundaries
        if index < story_start:
            return False, "before_story_start"
        if index >= story_end:
            return False, "after_story_end"
        
        # Skip very short sections (likely noise)
        if len(content) < self.min_section_length:
            return False, f"too_short ({len(content)} chars)"
        
        # In aggressive mode, skip sections without narrative indicators
        if self.aggressive:
            has_narrative = self._has_narrative_content(content)
            if not has_narrative:
                return False, "no_narrative_content"
        
        return True, ""
    
    def _has_narrative_content(self, content: str) -> bool:
        """Check if content appears to be narrative."""
        # Look for dialogue
        if re.search(r'["\'].*?["\']', content):
            return True
        
        # Look for action verbs common in narratives
        action_patterns = [
            r'\b(?:said|asked|replied|walked|ran|looked|saw|heard|felt)\b',
            r'\b(?:he|she|they)\s+(?:was|were|had|did)\b',
        ]
        for pattern in action_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return True
        
        # Check for sufficient prose (not just lists or short lines)
        lines = content.split('\n')
        long_lines = [l for l in lines if len(l) > 50]
        if len(long_lines) >= 3:
            return True
        
        return False
    
    def _clean_whitespace(self, text: str) -> str:
        """Clean up extra whitespace."""
        # Replace multiple newlines with double newline
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        # Remove trailing whitespace from lines
        lines = [line.rstrip() for line in text.split('\n')]
        
        # Remove leading/trailing empty lines
        while lines and not lines[0]:
            lines.pop(0)
        while lines and not lines[-1]:
            lines.pop()
        
        return '\n'.join(lines)
    
    def filter_pages(self, pages: List[str]) -> FilterResult:
        """
        Filter content from a list of pages.
        
        Useful when PDF pages are already separated.
        
        Args:
            pages: List of page content strings
            
        Returns:
            FilterResult with combined filtered content
        """
        # Join pages and filter
        full_text = '\n\n'.join(pages)
        return self.filter(full_text)
    
    def get_filter_stats(self, text: str) -> dict:
        """
        Get statistics about what would be filtered without actually filtering.
        
        Useful for debugging/preview.
        """
        sections = self._split_into_sections(text)
        story_start, story_end = self._find_story_boundaries(sections)
        
        stats = {
            "total_sections": len(sections),
            "story_start_section": story_start,
            "story_end_section": story_end,
            "sections_to_keep": 0,
            "sections_to_remove": 0,
            "removal_reasons": {}
        }
        
        for i, (header, content) in enumerate(sections):
            should_keep, reason = self._should_keep_section(
                header, content, i, story_start, story_end
            )
            
            if should_keep:
                stats["sections_to_keep"] += 1
            else:
                stats["sections_to_remove"] += 1
                stats["removal_reasons"][reason] = stats["removal_reasons"].get(reason, 0) + 1
        
        return stats


