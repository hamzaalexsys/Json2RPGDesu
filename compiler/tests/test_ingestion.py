"""
Tests for ingestion module (PDF parsing and text chunking).
"""

import pytest
from pathlib import Path

from compiler.ingestion.pdf_parser import PDFParser, PDFDocument
from compiler.ingestion.chunker import SemanticChunker, TextChunk


class TestSemanticChunker:
    """Tests for SemanticChunker."""
    
    def test_chunk_simple_text(self):
        """Test chunking simple text."""
        chunker = SemanticChunker(max_chunk_size=100, overlap=10)
        text = "This is a simple test. " * 50
        
        chunks = chunker.chunk(text)
        
        assert len(chunks) > 0
        assert all(isinstance(c, TextChunk) for c in chunks)
    
    def test_chunk_preserves_content(self):
        """Test that chunking preserves all content."""
        chunker = SemanticChunker(max_chunk_size=500, overlap=50)
        text = "Hello world. This is a test paragraph.\n\nThis is another paragraph."
        
        chunks = chunker.chunk(text)
        
        # Content should be preserved (accounting for overlap)
        combined = " ".join(c.content for c in chunks)
        assert "Hello world" in combined
        assert "test paragraph" in combined
        assert "another paragraph" in combined
    
    def test_chunk_respects_max_size(self):
        """Test that chunks respect max size."""
        max_size = 100
        chunker = SemanticChunker(max_chunk_size=max_size, overlap=10)
        text = "Word " * 1000
        
        chunks = chunker.chunk(text)
        
        # Most chunks should be within limit (some may exceed slightly due to word boundaries)
        for chunk in chunks:
            assert chunk.token_count <= max_size * 1.5  # Allow some tolerance
    
    def test_chunk_with_semantic_boundaries(self):
        """Test chunking respects semantic boundaries."""
        chunker = SemanticChunker(max_chunk_size=200, overlap=20)
        text = """Chapter 1
        
This is the first paragraph of chapter one. It contains important information.

This is the second paragraph. It continues the story.

Chapter 2

This is chapter two. A new beginning."""
        
        chunks = chunker.chunk(text)
        
        assert len(chunks) > 0
        # Check that chunks have content
        assert all(c.content.strip() for c in chunks)
    
    def test_chunk_ids_unique(self):
        """Test that chunk IDs are unique."""
        chunker = SemanticChunker()
        text = "Test content. " * 100
        
        chunks = chunker.chunk(text)
        ids = [c.id for c in chunks]
        
        assert len(ids) == len(set(ids))
    
    def test_chunk_metadata(self):
        """Test that chunks have metadata."""
        chunker = SemanticChunker()
        text = "Test content."
        
        chunks = chunker.chunk(text, source_file="test.txt", base_metadata={"key": "value"})
        
        assert len(chunks) > 0
        assert chunks[0].metadata.get("source_file") == "test.txt"
        assert chunks[0].metadata.get("key") == "value"
    
    def test_count_tokens(self):
        """Test token counting."""
        chunker = SemanticChunker()
        text = "Hello world"
        
        count = chunker.count_tokens(text)
        
        assert count > 0
        assert count < 10  # "Hello world" should be ~2-3 tokens
    
    def test_empty_text(self):
        """Test handling empty text."""
        chunker = SemanticChunker()
        
        chunks = chunker.chunk("")
        
        assert len(chunks) == 0
    
    def test_chunk_by_pages(self):
        """Test chunking pages."""
        chunker = SemanticChunker()
        pages = [
            "This is page one content.",
            "This is page two content.",
            "This is page three content."
        ]
        
        chunks = chunker.chunk_by_pages(pages, source_file="test.pdf")
        
        assert len(chunks) > 0
        # Each chunk should have page number in metadata
        assert all("page_number" in c.metadata for c in chunks)


class TestPDFParser:
    """Tests for PDFParser."""
    
    def test_parser_initialization(self):
        """Test parser initialization."""
        parser = PDFParser()
        # Should not raise
        assert parser is not None
    
    def test_parse_nonexistent_file(self):
        """Test parsing nonexistent file."""
        parser = PDFParser()
        result = parser.parse("nonexistent.pdf")
        assert result is None
    
    def test_parse_text_file(self, temp_dir):
        """Test parsing text file."""
        # Create a text file
        text_file = temp_dir / "test.txt"
        text_file.write_text("This is test content.")
        
        parser = PDFParser()
        result = parser.parse_text_file(text_file)
        
        assert result is not None
        assert isinstance(result, PDFDocument)
        assert "test content" in result.full_text
    
    def test_is_available(self):
        """Test checking if PDF parsing is available."""
        parser = PDFParser()
        # Should return True or False without error
        assert isinstance(parser.is_available, bool)

