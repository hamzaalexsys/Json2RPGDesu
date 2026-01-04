"""
PDF parser for extracting text from PDF files.

Supports multiple extraction methods for robustness.
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Try to import PDF libraries
try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False


@dataclass
class PDFPage:
    """Represents a single PDF page."""
    page_number: int
    text: str
    metadata: Dict[str, Any]


@dataclass
class PDFDocument:
    """Represents a parsed PDF document."""
    filename: str
    pages: List[PDFPage]
    metadata: Dict[str, Any]
    total_pages: int
    
    @property
    def full_text(self) -> str:
        """Get the full text of the document."""
        return "\n\n".join(page.text for page in self.pages)
    
    def get_page_text(self, page_number: int) -> Optional[str]:
        """Get text from a specific page."""
        for page in self.pages:
            if page.page_number == page_number:
                return page.text
        return None


class PDFParser:
    """
    Parser for extracting text from PDF files.
    
    Uses pdfplumber as primary method and PyPDF2 as fallback.
    
    Example:
        parser = PDFParser()
        doc = parser.parse("book.pdf")
        print(doc.full_text)
    """
    
    def __init__(self, prefer_pdfplumber: bool = True):
        """
        Initialize the PDF parser.
        
        Args:
            prefer_pdfplumber: Whether to prefer pdfplumber over PyPDF2
        """
        self.prefer_pdfplumber = prefer_pdfplumber
        self._check_availability()
    
    def _check_availability(self) -> None:
        """Check available PDF libraries."""
        if not PYPDF2_AVAILABLE and not PDFPLUMBER_AVAILABLE:
            logger.warning(
                "No PDF parsing libraries available. "
                "Install PyPDF2 or pdfplumber for PDF support."
            )
    
    @property
    def is_available(self) -> bool:
        """Check if PDF parsing is available."""
        return PYPDF2_AVAILABLE or PDFPLUMBER_AVAILABLE
    
    def parse(self, file_path: str | Path) -> Optional[PDFDocument]:
        """
        Parse a PDF file.
        
        Args:
            file_path: Path to the PDF file
            
        Returns:
            PDFDocument or None if parsing fails
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            logger.error(f"PDF file not found: {file_path}")
            return None
        
        if not file_path.suffix.lower() == '.pdf':
            logger.warning(f"File may not be a PDF: {file_path}")
        
        # Try pdfplumber first if preferred and available
        if self.prefer_pdfplumber and PDFPLUMBER_AVAILABLE:
            doc = self._parse_with_pdfplumber(file_path)
            if doc:
                return doc
        
        # Try PyPDF2
        if PYPDF2_AVAILABLE:
            doc = self._parse_with_pypdf2(file_path)
            if doc:
                return doc
        
        # Try pdfplumber as fallback if not preferred
        if not self.prefer_pdfplumber and PDFPLUMBER_AVAILABLE:
            doc = self._parse_with_pdfplumber(file_path)
            if doc:
                return doc
        
        logger.error(f"Failed to parse PDF: {file_path}")
        return None
    
    def _parse_with_pdfplumber(self, file_path: Path) -> Optional[PDFDocument]:
        """Parse PDF using pdfplumber."""
        try:
            pages = []
            metadata = {}
            
            with pdfplumber.open(file_path) as pdf:
                metadata = pdf.metadata or {}
                
                for i, page in enumerate(pdf.pages, 1):
                    text = page.extract_text() or ""
                    pages.append(PDFPage(
                        page_number=i,
                        text=text,
                        metadata={
                            "width": page.width,
                            "height": page.height
                        }
                    ))
            
            logger.info(f"Parsed {len(pages)} pages with pdfplumber")
            
            return PDFDocument(
                filename=file_path.name,
                pages=pages,
                metadata=metadata,
                total_pages=len(pages)
            )
            
        except Exception as e:
            logger.error(f"pdfplumber failed: {e}")
            return None
    
    def _parse_with_pypdf2(self, file_path: Path) -> Optional[PDFDocument]:
        """Parse PDF using PyPDF2."""
        try:
            pages = []
            metadata = {}
            
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                metadata = dict(reader.metadata) if reader.metadata else {}
                
                for i, page in enumerate(reader.pages, 1):
                    text = page.extract_text() or ""
                    pages.append(PDFPage(
                        page_number=i,
                        text=text,
                        metadata={}
                    ))
            
            logger.info(f"Parsed {len(pages)} pages with PyPDF2")
            
            return PDFDocument(
                filename=file_path.name,
                pages=pages,
                metadata=metadata,
                total_pages=len(pages)
            )
            
        except Exception as e:
            logger.error(f"PyPDF2 failed: {e}")
            return None
    
    def parse_text_file(self, file_path: str | Path) -> Optional[PDFDocument]:
        """
        Parse a plain text file as if it were a single-page document.
        
        Args:
            file_path: Path to the text file
            
        Returns:
            PDFDocument with single page
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            logger.error(f"Text file not found: {file_path}")
            return None
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            
            return PDFDocument(
                filename=file_path.name,
                pages=[PDFPage(page_number=1, text=text, metadata={})],
                metadata={"type": "text_file"},
                total_pages=1
            )
            
        except Exception as e:
            logger.error(f"Failed to read text file: {e}")
            return None


def parse_pdf(file_path: str | Path) -> Optional[str]:
    """
    Convenience function to parse a PDF and return full text.
    
    Args:
        file_path: Path to the PDF file
        
    Returns:
        Full text content or None
    """
    parser = PDFParser()
    doc = parser.parse(file_path)
    return doc.full_text if doc else None

