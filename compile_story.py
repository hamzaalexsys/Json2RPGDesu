#!/usr/bin/env python3
"""
Simple script to compile a PDF/text into a playable story.json

Usage:
    python compile_story.py path/to/your/book.pdf
    python compile_story.py path/to/story.txt
    python compile_story.py --text "Your story text here..."
    python compile_story.py --text "..." --verbose  # For detailed logging
"""

import asyncio
import sys
import argparse
from pathlib import Path
from datetime import datetime


def setup_compiler_logging(verbose=False, log_file=None):
    """Set up logging for the compiler."""
    from compiler.logging_config import setup_logging
    
    level = "DEBUG" if verbose else "INFO"
    return setup_logging(level=level, log_file=log_file, verbose=verbose)


async def compile_story(input_path=None, text=None, output="compiled_story.json", verbose=False):
    """Compile a story from PDF, text file, or direct text."""
    # Set up logging first
    log_file = Path("compiler_log.txt") if verbose else None
    setup_compiler_logging(verbose=verbose, log_file=log_file)
    
    from compiler.orchestrator import Orchestrator
    from compiler.logging_config import get_logger
    
    logger = get_logger("compile_story")
    
    print("=" * 60)
    print("NARRATIVE-TO-ENGINE COMPILER")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    print("")
    
    if verbose:
        print(f"[INFO] Verbose logging enabled - also writing to {log_file}")
        print("")
    
    orchestrator = Orchestrator()
    
    try:
        if text:
            logger.info(f"Compiling from text input ({len(text)} characters)")
            result = await orchestrator.compile_text(text)
        elif input_path:
            input_file = Path(input_path)
            if not input_file.exists():
                logger.error(f"File not found: {input_path}")
                return False
            
            if input_file.suffix.lower() == '.pdf':
                logger.info(f"Compiling PDF: {input_file.name}")
                result = await orchestrator.compile_pdf(input_file)
            else:
                logger.info(f"Compiling text file: {input_file.name}")
                text_content = input_file.read_text(encoding='utf-8')
                logger.debug(f"Read {len(text_content)} characters from file")
                result = await orchestrator.compile_text(text_content)
        else:
            logger.error("No input provided!")
            return False
        
        print("")
        print("=" * 60)
        
        # Always save the story if we have one (even with validation issues)
        output_path = Path(output)
        if result.get("story"):
            saved_path = orchestrator.save_story(result["story"], output_path.name, output_path.parent or Path("."))
        else:
            saved_path = None
        
        if result["success"]:
            print("[SUCCESS] COMPILATION SUCCESSFUL!")
            print("=" * 60)
            print(f"Output file: {saved_path}")
            print(f"Statistics:")
            print(f"   - Scenes: {result['stats'].get('scene_count', result['stats'].get('total_scenes', 0))}")
            print(f"   - Entities: {result['stats'].get('entity_count', 0)}")
            print(f"   - Relationships: {result['stats'].get('relationship_count', 0)}")
            print(f"   - Duration: {result['stats'].get('duration_seconds', 0):.1f}s")
            
            if result.get("warnings"):
                print(f"   - Warnings: {len(result['warnings'])}")
            
            if result.get("issues"):
                print(f"   - Remaining issues: {len(result['issues'])}")
            
            print("=" * 60)
            print(f"\nTo test with the game engine, run:")
            print(f"   python main.py --story {saved_path}")
            
            if verbose and log_file:
                print(f"\nFull log written to: {log_file}")
            
            return True
        else:
            print("[WARNING] COMPILATION COMPLETED WITH ISSUES!")
            print("=" * 60)
            if saved_path:
                print(f"Output file: {saved_path} (saved despite validation issues)")
                print(f"Statistics:")
                print(f"   - Scenes: {result['stats'].get('scene_count', result['stats'].get('total_scenes', 0))}")
                print(f"   - Entities: {result['stats'].get('entity_count', 0)}")
                print(f"   - Relationships: {result['stats'].get('relationship_count', 0)}")
                print(f"   - Duration: {result['stats'].get('duration_seconds', 0):.1f}s")
            print("")
            print("Validation issues found:")
            for issue in result.get("issues", [])[:10]:
                issue_type = issue.get('type', 'ERROR')
                issue_msg = issue.get('message', 'Unknown error')
                print(f"   - [{issue_type}] {issue_msg}")
            
            if len(result.get("issues", [])) > 10:
                print(f"   ... and {len(result['issues']) - 10} more issues")
            
            if saved_path:
                print("")
                print(f"Story was saved. You can still try to play it:")
                print(f"   python main.py --story {saved_path}")
            
            return False
            
    except Exception as e:
        logger.exception(f"Error during compilation: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Compile PDF/text to story.json for the game engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
EXAMPLES:
  python compile_story.py book.pdf
  python compile_story.py story.txt -o my_story.json
  python compile_story.py --text "Once upon a time..."
  python compile_story.py book.pdf --verbose  # Detailed logging
"""
    )
    parser.add_argument("input", nargs="?", help="Path to PDF or text file")
    parser.add_argument("--text", "-t", help="Direct text input")
    parser.add_argument("--output", "-o", default="compiled_story.json", help="Output file name")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging (writes to compiler_log.txt)")
    
    args = parser.parse_args()
    
    if not args.input and not args.text:
        parser.print_help()
        return
    
    success = asyncio.run(compile_story(args.input, args.text, args.output, args.verbose))
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

